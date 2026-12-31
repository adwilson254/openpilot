import ast
import json
from pathlib import Path
from types import SimpleNamespace

from openpilot.cereal import log
from openpilot.selfdrive.openrivian import cereal2mqtt, mqtt_target
from openpilot.selfdrive.openrivian.params_bridge import ParamsBridge
from openpilot.selfdrive.openrivian.process_gating import openrivian_enabled, service_enabled

OPENRIVIAN = Path(__file__).resolve().parents[1]


KNOWN_PARAMS = {
  "LongitudinalPersonality",
  "Mads",
  "AutoLaneChangeTimer",
  "DisengageOnAccelerator",
  "QuietMode",
  "SpeedLimitPolicy",
  "SpeedLimitValueOffset",
  "OpenRivianEnabled",
  "OpenRivianTelemetryDisabled",
  "OpenRivianMqttHost",
  "OpenRivianMqttPort",
}


class FakeParams:
  def __init__(self, values=None):
    self.values = dict(values or {})

  def check_key(self, key):
    if key not in KNOWN_PARAMS:
      raise KeyError(key)
    return key

  def get_bool(self, key):
    return bool(self.values.get(key, False))

  def put_bool(self, key, val, block=False):
    del block
    self.check_key(key)
    self.values[key] = bool(val)

  def put(self, key, val, block=False):
    del block
    self.check_key(key)
    self.values[key] = val

  def get(self, key, return_default=False):
    del return_default
    return self.values.get(key)


class FakeClient:
  def __init__(self):
    self.published = []
    self.subscribed = []

  def publish(self, topic, payload, retain=False):
    self.published.append((topic, payload, retain))

  def subscribe(self, topic):
    self.subscribed.append(topic)


class FakeMsg:
  def __init__(self, topic, payload):
    self.topic = topic
    self.payload = payload.encode() if isinstance(payload, str) else payload


def test_rivian_enables_mqtt_and_records_the_flag():
  params = FakeParams()
  assert openrivian_enabled(False, params, SimpleNamespace(brand="rivian"))
  assert params.get_bool("OpenRivianEnabled")


def test_other_brands_stay_off_until_opt_in():
  params = FakeParams()
  assert not openrivian_enabled(True, params, SimpleNamespace(brand="toyota"))
  params.values["OpenRivianEnabled"] = True
  assert openrivian_enabled(True, params, SimpleNamespace(brand="toyota"))


def test_service_disable_flag_stops_the_publisher():
  params = FakeParams({"OpenRivianEnabled": True, "OpenRivianTelemetryDisabled": True})
  car = SimpleNamespace(brand="toyota")
  assert not service_enabled("cereal2mqtt")(True, params, car)


def test_default_broker_is_the_evplay_tailscale_peer():
  status = {
    "Peer": {
      "node": {"HostName": "EVPlay", "DNSName": "evplay.tailc05ed.ts.net.", "TailscaleIPs": ["100.96.123.103"]},
    },
  }

  def run(*_args, **_kwargs):
    return SimpleNamespace(returncode=0, stdout=json.dumps(status))

  params = FakeParams()
  assert mqtt_target.broker_target(params, run=run) == ("100.96.123.103", 1883)


def test_configured_broker_host_overrides_the_tailscale_lookup():
  params = FakeParams()
  params.values["OpenRivianMqttHost"] = "garage-broker"
  params.values["OpenRivianMqttPort"] = "1884"
  assert mqtt_target.broker_target(params, run=lambda *_a, **_k: None) == ("garage-broker", 1884)


def test_publish_state_emits_gear_and_speed():
  cereal2mqtt._pub_state.clear()
  client = FakeClient()
  wheel = SimpleNamespace(fl=1.0, fr=1.0, rl=1.0, rr=1.0)
  cruise = SimpleNamespace(enabled=False, speed=0.0, available=True)
  car_state = SimpleNamespace(
    vEgo=10.0, standstill=False, aEgo=0.1, gasPressed=False, brakePressed=False,
    steeringAngleDeg=1.5, steeringTorque=0.2, steeringTorqueEps=0.2, wheelSpeeds=wheel,
    gearShifter="drive", doorOpen=False, seatbeltUnlatched=False, leftBlinker=False,
    rightBlinker=False, fuelGauge=0.0, charging=False, leftBlindspot=False,
    rightBlindspot=False, cruiseState=cruise,
  )
  class Sub:
    updated = {"carState": True}
    def __getitem__(self, key):
      return car_state

  cereal2mqtt.publish_state(client, Sub())
  topics = {topic: payload for topic, payload, _retain in client.published}
  assert '"value": 10.0' in topics["openrivian/vehicle/powertrain/speed_ms"]
  assert '"value": "drive"' in topics["openrivian/vehicle/powertrain/gear"]
  assert "openrivian/vehicle/powertrain/soc" not in topics


def test_on_change_topic_waits_for_a_new_value():
  cereal2mqtt._pub_state.clear()
  client = FakeClient()
  cereal2mqtt.publish_safely(client, "openrivian/vehicle/powertrain/gear", "park")
  cereal2mqtt.publish_safely(client, "openrivian/vehicle/powertrain/gear", "park")
  cereal2mqtt.publish_safely(client, "openrivian/vehicle/powertrain/gear", "drive")
  gears = [payload for topic, payload, _retain in client.published if topic.endswith("/gear")]
  assert gears == ['{"value": "park"}', '{"value": "drive"}']


def _radar_state_reader(present, d_rel=0.0, v_rel=0.0):
  ev = log.Event.new_message()
  rs = ev.init("radarState")
  rs.leadOne.present = present
  rs.leadOne.dRel = d_rel
  rs.leadOne.vRel = v_rel
  return ev.as_reader().radarState


class RadarSub:
  def __init__(self, radar_state):
    self.updated = {"radarState": True}
    self.radar_state = radar_state

  def __getitem__(self, key):
    assert key == "radarState"
    return self.radar_state


def test_publish_state_reads_real_radar_lead_present():
  cereal2mqtt._pub_state.clear()
  client = FakeClient()
  radar_state = _radar_state_reader(True, d_rel=42.5, v_rel=-3.25)
  assert radar_state.leadOne.present is True
  assert not hasattr(radar_state.leadOne, "status")

  cereal2mqtt.publish_state(client, RadarSub(radar_state))
  topics = {topic: payload for topic, payload, _retain in client.published}
  assert '"value": 42.5' in topics["openrivian/adas/radar/lead_one_d_rel"]
  assert '"value": -3.25' in topics["openrivian/adas/radar/lead_one_v_rel"]


def test_publish_state_reads_real_radar_lead_absent():
  cereal2mqtt._pub_state.clear()
  client = FakeClient()
  radar_state = _radar_state_reader(False, d_rel=42.5, v_rel=-3.25)
  assert radar_state.leadOne.present is False

  cereal2mqtt.publish_state(client, RadarSub(radar_state))
  topics = {topic: payload for topic, payload, _retain in client.published}
  assert '"value": -1' in topics["openrivian/adas/radar/lead_one_d_rel"]
  assert "openrivian/adas/radar/lead_one_v_rel" not in topics


def test_radar_decode_error_does_not_stop_publish_state():
  cereal2mqtt._pub_state.clear()
  client = FakeClient()

  class BrokenRadar:
    @property
    def leadOne(self):
      raise AttributeError("struct has no such member; name = status")

  cereal2mqtt.publish_state(client, RadarSub(BrokenRadar()))
  assert client.published == []


def test_cereal2mqtt_restarts_after_a_crash():
  tree = ast.parse((OPENRIVIAN.parents[1] / "system" / "manager" / "process_config.py").read_text())
  found = False
  for node in ast.walk(tree):
    if not isinstance(node, ast.Call):
      continue
    if not isinstance(node.func, ast.Name) or node.func.id != "RestartingPythonProcess":
      continue
    if node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "cereal2mqtt":
      found = True
      break
  assert found


def _bridge(values=None):
  params = FakeParams(values or {
    "LongitudinalPersonality": 1,
    "Mads": True,
    "AutoLaneChangeTimer": 2,
    "DisengageOnAccelerator": False,
    "QuietMode": False,
    "SpeedLimitPolicy": 3,
    "SpeedLimitValueOffset": 0,
  })
  return ParamsBridge(params), params


def test_connect_publishes_allowlisted_params_under_mqtt_names():
  bridge, _params = _bridge()
  client = FakeClient()
  bridge.on_connect(client)
  topics = {topic: payload for topic, payload, _retain in client.published}
  assert client.subscribed == ["openrivian/comma/set_param", "openrivian/comma/sync_params"]
  assert '"value": "1"' in topics["openrivian/comma/params/LongitudinalPersonality"]
  assert '"value": "1"' in topics["openrivian/comma/params/MadsEnabled"]
  assert '"value": "2"' in topics["openrivian/comma/params/AutoLaneChangeTimer"]
  assert '"value": "3"' in topics["openrivian/comma/params/SpeedLimitControlPolicy"]
  assert "openrivian/comma/params/ExperimentalMode" not in topics
  assert all(retain for topic, _payload, retain in client.published if topic.startswith("openrivian/comma/params/"))


def test_alias_write_updates_the_fork_param():
  bridge, params = _bridge()
  client = FakeClient()
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "MadsEnabled", "value": "0"}'))
  assert params.values["Mads"] is False
  payloads = [payload for _topic, payload, _retain in client.published]
  assert '{"value": "Set MadsEnabled=0"}' in payloads
  assert any(topic == "openrivian/comma/params/MadsEnabled" and '"value": "0"' in payload for topic, payload, _retain in client.published)


def test_quiet_drive_and_speed_policy_aliases_write_fork_keys():
  bridge, params = _bridge()
  client = FakeClient()
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "QuietDrive", "value": "1"}'))
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "SpeedLimitControlPolicy", "value": "4"}'))
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "AutoLaneChangeTimer", "value": "5"}'))
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "SpeedLimitValueOffset", "value": "-30"}'))
  assert params.values["QuietMode"] is True
  assert params.values["SpeedLimitPolicy"] == 4
  assert params.values["AutoLaneChangeTimer"] == 5
  assert params.values["SpeedLimitValueOffset"] == -30


def test_unknown_missing_and_invalid_writes_are_rejected():
  bridge, params = _bridge()
  client = FakeClient()
  before = dict(params.values)
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "IsOnroad", "value": "0"}'))
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "ExperimentalMode", "value": "1"}'))
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "LongitudinalPersonality", "value": "9"}'))
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", '{"key": "MadsEnabled", "value": "yes"}'))
  bridge.on_message(client, None, FakeMsg("openrivian/comma/set_param", "not-json"))
  assert params.values == before
  acks = [payload for topic, payload, _retain in client.published if topic == "openrivian/comma/param_ack"]
  assert acks == [
    '{"value": "Rejected: IsOnroad"}',
    '{"value": "Rejected: ExperimentalMode is not a param on this fork"}',
    '{"value": "Rejected: invalid LongitudinalPersonality"}',
    '{"value": "Rejected: invalid MadsEnabled"}',
    '{"value": "Rejected: bad JSON"}',
  ]


def test_sync_republishes_params():
  bridge, _params = _bridge()
  client = FakeClient()
  bridge.on_message(client, None, FakeMsg("openrivian/comma/sync_params", '{"action": "sync"}'))
  topics = [topic for topic, _payload, _retain in client.published]
  assert "openrivian/comma/params/QuietDrive" in topics
  assert '{"value": "Synced"}' in [payload for topic, payload, _retain in client.published if topic == "openrivian/comma/param_ack"]


def test_mqtt_daemons_nice_only_inside_main():
  for name in ("cereal2mqtt.py",):
    tree = ast.parse((OPENRIVIAN / name).read_text())
    for node in tree.body:
      if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        call = node.value
        if isinstance(call.func, ast.Attribute) and call.func.attr == "nice":
          raise AssertionError(f"{name} calls os.nice at import time")
      if isinstance(node, ast.FunctionDef) and node.name == "main":
        assert any(
          isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute) and child.func.attr == "nice"
          for child in ast.walk(node)
        )
