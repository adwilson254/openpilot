"""Publish already-decoded openpilot messages to the EV Play MQTT broker.

This reads cereal services. It does not subscribe to the raw CAN socket.
The paho-mqtt client is vendored in openpilot/third_party/paho_mqtt.
"""
import json
import logging
import os
import sys
import time
from pathlib import Path

_PAHO_ROOT = Path(__file__).resolve().parents[2] / "third_party" / "paho_mqtt"
if str(_PAHO_ROOT) not in sys.path:
  sys.path.insert(0, str(_PAHO_ROOT))

try:
  import paho.mqtt.client as mqtt
except ImportError:
  mqtt = None

import openpilot.cereal.messaging as messaging
from openpilot.selfdrive.openrivian.mqtt_target import broker_target
from openpilot.selfdrive.openrivian.params_bridge import ParamsBridge

# The loop ticks at BASE_TICK_HZ. Each topic then keeps its own rate.
# Motion stays at 20 Hz. Location stays at 10 Hz. Other numbers go out at 2 Hz.
# Flags publish when the value changes, with a 30 s heartbeat, and are retained.
BASE_TICK_HZ = 20.0
HIGH_RATE_HZ = 20.0
MID_RATE_HZ = 10.0
NORMAL_RATE_HZ = 2.0
HEARTBEAT_S = 30.0
SLEEP_DUR = 1.0 / BASE_TICK_HZ

HIGH_RATE_TOPICS = {
  "openrivian/vehicle/dynamics/accel_x",
  "openrivian/vehicle/dynamics/accel_y",
  "openrivian/vehicle/dynamics/accel_z",
  "openrivian/vehicle/powertrain/a_ego",
  "openrivian/vehicle/powertrain/speed_ms",
  "openrivian/vehicle/powertrain/speed_mph",
  "openrivian/vehicle/controls/steering_angle_deg",
}

MID_RATE_TOPICS = {
  "openrivian/vehicle/location/latitude",
  "openrivian/vehicle/location/longitude",
  "openrivian/vehicle/location/altitude",
  "openrivian/vehicle/location/bearing",
}

ON_CHANGE_TOPICS = {
  "openrivian/vehicle/powertrain/standstill",
  "openrivian/vehicle/powertrain/gear",
  "openrivian/vehicle/powertrain/charging",
  "openrivian/vehicle/powertrain/ignition",
  "openrivian/vehicle/controls/gas_pressed",
  "openrivian/vehicle/controls/brake_pressed",
  "openrivian/vehicle/controls/left_blinker",
  "openrivian/vehicle/controls/right_blinker",
  "openrivian/vehicle/body/door_open",
  "openrivian/vehicle/body/seatbelt_unlatched",
  "openrivian/vehicle/adas/left_blindspot",
  "openrivian/vehicle/adas/right_blindspot",
  "openrivian/vehicle/adas/cruise_enabled",
  "openrivian/vehicle/adas/cruise_available",
  "openrivian/adas/enabled",
  "openrivian/adas/active",
  "openrivian/adas/alert_text1",
  "openrivian/adas/alert_text2",
  "openrivian/adas/alert_status",
  "openrivian/adas/personality",
  "openrivian/device/hardware/camerad_running",
  "openrivian/health/sched_demoted",
  "openrivian/health/sched_nice_max",
  "openrivian/health/comm_issue",
}

SCHED_WATCH_PREFIXES = (
  "camerad",
  "pandad",
  "loggerd",
  "selfdrive.selfd",
  "selfdrive.contr",
  "selfdrive.model",
  "selfdrive.locat",
  "selfdrive.car.c",
  "selfdrive.ui.ui",
)

COMM_ISSUE_EVENTS = {"commIssue", "commIssueAvgFreq"}

SUBSCRIPTIONS = [
  "carState", "deviceState", "gpsLocationExternal", "pandaStates",
  "selfdriveState", "radarState", "managerState", "accelerometer",
  "procLog", "onroadEvents",
]

ALIVE_TOPIC = "openrivian/health/telemetry_alive"

logger = logging.getLogger("openrivian.cereal2mqtt")
_pub_state: dict = {}


def _enum_name(value) -> str:
  text = str(value)
  return text.rsplit(".", 1)[-1]


def _should_publish(topic, val, now) -> bool:
  last = _pub_state.get(topic)
  if topic in ON_CHANGE_TOPICS:
    if last is None:
      return True
    last_val, last_time = last
    return val != last_val or (now - last_time) >= HEARTBEAT_S
  hz = HIGH_RATE_HZ if topic in HIGH_RATE_TOPICS else MID_RATE_HZ if topic in MID_RATE_TOPICS else NORMAL_RATE_HZ
  if last is None:
    return True
  return (now - last[1]) >= (1.0 / hz)


def publish_safely(client, topic, payload) -> None:
  try:
    val = payload
    if isinstance(val, float):
      val = round(val, 4)
    now = time.monotonic()
    if not _should_publish(topic, val, now):
      return
    retain = topic in ON_CHANGE_TOPICS
    client.publish(topic, json.dumps({"value": val}), retain=retain)
    _pub_state[topic] = (val, now)
  except Exception as e:
    logger.debug("publish failed for %s: %s", topic, e)


def on_connect(client, userdata, flags, rc) -> None:
  del flags
  if rc == 0:
    try:
      client.publish(ALIVE_TOPIC, json.dumps({"value": True}), retain=True)
    except Exception as e:
      logger.debug("alive publish failed: %s", e)
    if userdata is not None:
      try:
        userdata.on_connect(client)
      except Exception as e:
        logger.debug("param publish failed: %s", e)
  else:
    logger.error("MQTT connect failed: %s", rc)


def on_message(client, userdata, msg) -> None:
  if userdata is None:
    return
  try:
    userdata.on_message(client, userdata, msg)
  except Exception as e:
    logger.debug("param message failed: %s", e)


def build_client():
  return mqtt.Client(mqtt.CallbackAPIVersion.VERSION1)


def publish_state(client, sm) -> None:
  if sm.updated.get("accelerometer"):
    try:
      v = sm["accelerometer"].acceleration.v
      if len(v) >= 3:
        publish_safely(client, "openrivian/vehicle/dynamics/accel_x", float(v[0]))
        publish_safely(client, "openrivian/vehicle/dynamics/accel_y", float(v[1]))
        publish_safely(client, "openrivian/vehicle/dynamics/accel_z", float(v[2]))
    except Exception as e:
      logger.debug("accelerometer decode failed: %s", e)

  if sm.updated.get("carState"):
    cs = sm["carState"]
    publish_safely(client, "openrivian/vehicle/powertrain/speed_ms", cs.vEgo)
    publish_safely(client, "openrivian/vehicle/powertrain/speed_mph", cs.vEgo * 2.23694)
    publish_safely(client, "openrivian/vehicle/powertrain/standstill", cs.standstill)
    publish_safely(client, "openrivian/vehicle/powertrain/a_ego", cs.aEgo)
    publish_safely(client, "openrivian/vehicle/controls/gas_pressed", cs.gasPressed)
    publish_safely(client, "openrivian/vehicle/controls/brake_pressed", cs.brakePressed)
    publish_safely(client, "openrivian/vehicle/controls/steering_angle_deg", cs.steeringAngleDeg)
    publish_safely(client, "openrivian/vehicle/controls/steering_torque", cs.steeringTorque)
    publish_safely(client, "openrivian/vehicle/controls/steering_torque_eps", cs.steeringTorqueEps)
    ws = cs.wheelSpeeds
    publish_safely(client, "openrivian/vehicle/powertrain/wheel_speed_fl", ws.fl)
    publish_safely(client, "openrivian/vehicle/powertrain/wheel_speed_fr", ws.fr)
    publish_safely(client, "openrivian/vehicle/powertrain/wheel_speed_rl", ws.rl)
    publish_safely(client, "openrivian/vehicle/powertrain/wheel_speed_rr", ws.rr)
    publish_safely(client, "openrivian/vehicle/powertrain/gear", _enum_name(cs.gearShifter))
    publish_safely(client, "openrivian/vehicle/body/door_open", cs.doorOpen)
    publish_safely(client, "openrivian/vehicle/body/seatbelt_unlatched", cs.seatbeltUnlatched)
    publish_safely(client, "openrivian/vehicle/controls/left_blinker", cs.leftBlinker)
    publish_safely(client, "openrivian/vehicle/controls/right_blinker", cs.rightBlinker)
    if cs.fuelGauge > 0:
      publish_safely(client, "openrivian/vehicle/powertrain/soc", cs.fuelGauge * 100.0)
    publish_safely(client, "openrivian/vehicle/powertrain/charging", cs.charging)
    publish_safely(client, "openrivian/vehicle/adas/left_blindspot", cs.leftBlindspot)
    publish_safely(client, "openrivian/vehicle/adas/right_blindspot", cs.rightBlindspot)
    publish_safely(client, "openrivian/vehicle/adas/cruise_enabled", cs.cruiseState.enabled)
    publish_safely(client, "openrivian/vehicle/adas/cruise_speed_mph", cs.cruiseState.speed * 2.23694)
    publish_safely(client, "openrivian/vehicle/adas/cruise_available", cs.cruiseState.available)

  if sm.updated.get("selfdriveState"):
    ss = sm["selfdriveState"]
    publish_safely(client, "openrivian/adas/enabled", ss.enabled)
    publish_safely(client, "openrivian/adas/active", ss.active)
    publish_safely(client, "openrivian/adas/alert_text1", str(ss.alertText1))
    publish_safely(client, "openrivian/adas/alert_text2", str(ss.alertText2))
    publish_safely(client, "openrivian/adas/alert_status", _enum_name(ss.alertStatus))
    publish_safely(client, "openrivian/adas/personality", _enum_name(ss.personality))

  if sm.updated.get("radarState"):
    try:
      rs = sm["radarState"]
      if rs.leadOne.present:
        publish_safely(client, "openrivian/adas/radar/lead_one_d_rel", rs.leadOne.dRel)
        publish_safely(client, "openrivian/adas/radar/lead_one_v_rel", rs.leadOne.vRel)
      else:
        publish_safely(client, "openrivian/adas/radar/lead_one_d_rel", -1)
    except Exception as e:
      logger.debug("radarState decode failed: %s", e)

  if sm.updated.get("managerState"):
    for proc in sm["managerState"].processes:
      if proc.name == "camerad":
        publish_safely(client, "openrivian/device/hardware/camerad_running", proc.running)
        break

  if sm.updated.get("deviceState"):
    ds = sm["deviceState"]
    if len(ds.cpuTempC) > 0:
      publish_safely(client, "openrivian/device/hardware/cpu_temp_c", ds.cpuTempC[0])
    publish_safely(client, "openrivian/device/hardware/memory_usage_percent", ds.memoryUsagePercent)
    publish_safely(client, "openrivian/device/hardware/free_space_percent", ds.freeSpacePercent)
    publish_safely(client, "openrivian/device/power/draw_w", ds.powerDrawW)

  if sm.updated.get("pandaStates") and len(sm["pandaStates"]) > 0:
    ps = sm["pandaStates"][0]
    ignition = bool(ps.ignitionLine or ps.ignitionCan)
    publish_safely(client, "openrivian/vehicle/powertrain/ignition", ignition)
    publish_safely(client, "openrivian/device/hardware/voltage", ps.voltage / 1000.0)

  if sm.updated.get("gpsLocationExternal"):
    gps = sm["gpsLocationExternal"]
    if gps.hasFix:
      publish_safely(client, "openrivian/vehicle/location/latitude", gps.latitude)
      publish_safely(client, "openrivian/vehicle/location/longitude", gps.longitude)
      publish_safely(client, "openrivian/vehicle/location/altitude", gps.altitude)
      publish_safely(client, "openrivian/vehicle/location/bearing", float(gps.bearingDeg) % 360.0)

  if sm.updated.get("procLog"):
    try:
      watched = [int(p.nice) for p in sm["procLog"].procs
                 if str(p.name).startswith(SCHED_WATCH_PREFIXES)]
      if watched:
        publish_safely(client, "openrivian/health/sched_nice_max", max(watched))
        publish_safely(client, "openrivian/health/sched_demoted", max(watched) > 0)
    except Exception as e:
      logger.debug("procLog decode failed: %s", e)

  if sm.updated.get("onroadEvents"):
    try:
      names = {str(event.name) for event in sm["onroadEvents"]}
      publish_safely(client, "openrivian/health/comm_issue", bool(names & COMM_ISSUE_EVENTS))
    except Exception as e:
      logger.debug("onroadEvents decode failed: %s", e)


def _idle_forever(reason: str) -> None:
  logger.error("%s -- idling", reason)
  while True:
    time.sleep(60)


def main() -> None:
  try:
    os.nice(19)
  except Exception:
    pass

  logging.basicConfig(level=logging.INFO)
  logger.info("starting cereal to MQTT bridge")

  if mqtt is None:
    _idle_forever("vendored paho-mqtt failed to import")

  from openpilot.common.params import Params
  params = Params()
  bridge = ParamsBridge(params)

  client = build_client()
  client.user_data_set(bridge)
  client.on_connect = on_connect
  client.on_message = on_message
  client.will_set(ALIVE_TOPIC, json.dumps({"value": False}), retain=True)
  connected = False
  while not connected:
    host, port = broker_target(params)
    try:
      client.connect(host, port, 60)
      connected = True
      logger.info("connected to MQTT broker %s:%s", host, port)
    except OSError:
      logger.info("MQTT broker %s:%s not ready, retrying", host, port)
      time.sleep(2)

  client.loop_start()
  sm = messaging.SubMaster(SUBSCRIPTIONS)
  while True:
    sm.update(0)
    publish_state(client, sm)
    time.sleep(SLEEP_DUR)


if __name__ == "__main__":
  main()
