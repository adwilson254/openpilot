"""Allowlisted MQTT access to this fork's user-facing settings Params.

The EV Play broker has no password, so this bridge writes only real Params
keys that the settings UI exposes. MQTT key names are those Param names.
"""
import json
import logging
import math

logger = logging.getLogger("openrivian.params_bridge")

SET_TOPIC = "openrivian/comma/set_param"
SYNC_TOPIC = "openrivian/comma/sync_params"
ACK_TOPIC = "openrivian/comma/param_ack"
PARAM_TOPIC_PREFIX = "openrivian/comma/params/"

BOOL = "bool"
INT = "int"
FLOAT = "float"


def _bool(key):
  return key, {"kind": BOOL}


def _int(key, minimum, maximum, values=None):
  spec = {"kind": INT, "min": minimum, "max": maximum}
  if values is not None:
    spec["values"] = values
  return key, spec


def _float(key, minimum, maximum):
  return key, {"kind": FLOAT, "min": minimum, "max": maximum}


def _custom_offsets():
  entries = []
  for limit in range(20, 151, 10):
    entries.append(_int(f"SpeedLimitCustomKph{limit}", limit, round(limit * 1.2)))
  for limit in range(10, 96, 5):
    entries.append(_int(f"SpeedLimitCustomMph{limit}", limit, round(limit * 1.2)))
  return entries


# User-facing settings from this fork's settings screens.
# Developer, reboot, calibration, torque overrides, secrets, and other brands are omitted.
ALLOWLIST = dict([
  _bool("OpenpilotEnabledToggle"),
  _bool("DisengageOnAccelerator"),
  _bool("IsLdwEnabled"),
  _bool("AlwaysOnDM"),
  _bool("RecordFront"),
  _bool("RecordAudio"),
  _bool("IsMetric"),
  _int("LongitudinalPersonality", 0, 2, (0, 1, 2)),
  _bool("IntelligentCruiseButtonManagement"),
  _bool("SmartCruiseControlVision"),
  _bool("SmartCruiseControlMap"),
  _bool("CurveSpeedControl"),
  _bool("LegacySpeedControl"),
  _int("ModelSpeedBoost", 0, 20),
  _int("ModelSpeedBoostMinSpeed", 0, 60),
  _int("ModelSpeedBoostMaxSpeed", 30, 100),
  _bool("CustomAccIncrementsEnabled"),
  _int("CustomAccShortPressIncrement", 1, 10),
  _int("CustomAccLongPressIncrement", 1, 10, (1, 5, 10)),
  _int("SPStopDistance", 45, 60),
  _bool("SPStopDistancePersonality"),
  _int("SPFollowingTimeOffset", -20, 20),
  _bool("SPLiveSpeedCorrectionEnabled"),
  _int("SPCruiseSpeedOffset", -5, 5),
  _int("RivianCruiseButtonOffset", 0, 6),
  _int("RivianMaxCruiseSpeed", 0, 140),
  _bool("CustomLeadSensitivity"),
  _int("CameraLeadConfidence", 25, 50),
  _int("RadarLeadConfidence", 25, 50),
  _bool("SmoothLeadHandoffs"),
  _bool("IgnoreStationaryRadarGhosts"),
  _bool("RivianResumeEnabled"),
  _int("SpeedLimitMode", 0, 3, (0, 1, 2, 3)),
  _int("SpeedLimitPolicy", 0, 4, (0, 1, 2, 3, 4)),
  _int("SpeedLimitOffsetType", 0, 3, (0, 1, 2, 3)),
  _int("SpeedLimitValueOffset", -30, 30),
  *_custom_offsets(),
  _bool("Mads"),
  _bool("RivianEnhancedMads"),
  _bool("MadsMainCruiseAllowed"),
  _bool("MadsUnifiedEngagementMode"),
  _int("MadsSteeringMode", 0, 2, (0, 1, 2)),
  _int("MadsMinEngageSpeed", 0, 20),
  _bool("RivianEnableAngleSteering"),
  _int("RivianAngleSteerMinSpeed", 0, 40),
  _bool("LaneCenteringEnabled"),
  _float("LaneCenteringOffset", -0.30, 0.30),
  _float("LaneCenteringE2EAuthority", 0.0, 1.0),
  _float("LaneCenteringGain", 0.0, 1.0),
  _float("LaneCenteringDeadband", 0.0, 0.15),
  _bool("LaneCenteringSingleLine"),
  _float("LaneCenteringSingleLineEdgeDist", 1.20, 1.80),
  _float("LaneCenteringSingleLineLaneDist", 1.20, 1.80),
  _bool("LaneCenteringDisplay"),
  _int("AutoLaneChangeTimer", -1, 5),
  _bool("AutoLaneChangeBsmDelay"),
  _bool("RoadEdgeLaneChangeEnabled"),
  _int("BlinkerPauseLateralControl", 0, 1, (0, 1)),
  _int("BlinkerMinLateralControlSpeed", 0, 255),
  _int("BlinkerLateralReengageDelay", 0, 10),
  _bool("EnforceTorqueControl"),
  _bool("NeuralNetworkLateralControl"),
  _bool("RivianOfftrackCompensationEnabled"),
  _float("RivianOfftrackCompensationGain", 0.0, 1.0),
  _bool("LaneTurnDesire"),
  _float("LaneTurnValue", 5.0, 20.0),
  _bool("LagdToggle"),
  _bool("Blendful"),
  _bool("BlindSpot"),
  _bool("TorqueBar"),
  _bool("RainbowMode"),
  _bool("StandstillTimer"),
  _bool("RoadNameToggle"),
  _bool("GreenLightAlert"),
  _bool("LeadDepartAlert"),
  _bool("HideVEgoUI"),
  _bool("TrueVEgoUI"),
  _bool("GpsBadgeEnabled"),
  _bool("ShowTurnSignals"),
  _bool("RocketFuel"),
  _int("GpsBadgeSpeedAccMax", 3, 30),
  _int("GpsBadgeMatchTol", 0, 50),
  _int("GpsBadgeDebounce", 5, 40),
  _int("GpsBadgeGpsHold", 0, 100),
  _int("ChevronInfo", 0, 4, (0, 1, 2, 3, 4)),
  _int("DevUIInfo", 0, 3, (0, 1, 2, 3)),
  _int("OnroadScreenOffBrightness", 0, 22),
  _int("OnroadScreenOffTimer", 3, 600, (3, 5, 7, 10, 15, 30, 60, 120, 180, 240, 300, 360, 420, 480, 540, 600)),
  _int("InteractivityTimeout", 0, 120),
  _bool("ScreenSaverEnabled"),
  _int("ScreenSaverTimeout", 60, 600),
  _int("ScreenSaverText", 0, 3, (0, 1, 2, 3)),
  _bool("QuietMode"),
  _bool("OnroadUploads"),
  _int("MaxTimeOffroad", 0, 1800, (0, 5, 10, 15, 30, 60, 120, 180, 300, 600, 1440, 1800)),
  _int("DeviceBootMode", 0, 1, (0, 1)),
  _bool("SunnylinkEnabled"),
  _bool("EnableSunnylinkUploader"),
  _int("OsmAreaMode", 0, 1, (0, 1)),
])


def _parse_int(value: str):
  if value == "0":
    return 0
  if value.startswith("-"):
    digits = value[1:]
    if digits.isdigit() and not digits.startswith("0"):
      return int(value)
    return None
  if value.isdigit() and not value.startswith("0"):
    return int(value)
  return None


def _parse_float(value: str):
  body = value[1:] if value.startswith("-") else value
  if not body or body.count(".") > 1 or not body.replace(".", "", 1).isdigit():
    return None
  if body.startswith("0") and body not in ("0",) and not body.startswith("0."):
    return None
  try:
    parsed = float(value)
  except ValueError:
    return None
  if not math.isfinite(parsed):
    return None
  return parsed


def _value_ok(spec, value: str) -> bool:
  if spec["kind"] == BOOL:
    return value in ("0", "1")
  if spec["kind"] == INT:
    parsed = _parse_int(value)
    if parsed is None:
      return False
    if "values" in spec:
      return parsed in spec["values"]
    return spec["min"] <= parsed <= spec["max"]
  parsed = _parse_float(value)
  if parsed is None:
    return False
  return spec["min"] <= parsed <= spec["max"]


def _as_text(raw) -> str | None:
  if raw is None:
    return None
  if isinstance(raw, bool):
    return "1" if raw else "0"
  if isinstance(raw, (bytes, bytearray)):
    return raw.decode("utf-8", "replace")
  if isinstance(raw, float):
    text = f"{raw:.2f}".rstrip("0").rstrip(".")
    return text if text else "0"
  return str(raw)


class ParamsBridge:
  def __init__(self, params):
    self.params = params
    self.enabled = self._verified_keys()

  def _verified_keys(self) -> dict:
    enabled = {}
    for key, spec in ALLOWLIST.items():
      try:
        self.params.check_key(key)
      except Exception as e:
        logger.error("param %s is not writable on this fork: %s", key, e)
        continue
      enabled[key] = spec
    return enabled

  def publish_all(self, client) -> None:
    for key, spec in self.enabled.items():
      del spec
      try:
        text = _as_text(self.params.get(key, return_default=True))
      except Exception as e:
        logger.debug("param read failed for %s: %s", key, e)
        continue
      # Some bool settings have no stored default. The settings UI treats those as off.
      if text is None and self.enabled[key]["kind"] == BOOL:
        text = "0"
      if text is None:
        continue
      client.publish(PARAM_TOPIC_PREFIX + key, json.dumps({"value": text}), retain=True)

  def on_connect(self, client) -> None:
    client.subscribe(SET_TOPIC)
    client.subscribe(SYNC_TOPIC)
    self.publish_all(client)

  def on_message(self, client, userdata, msg) -> None:
    del userdata
    topic = msg.topic
    if topic not in (SET_TOPIC, SYNC_TOPIC):
      return
    try:
      payload = msg.payload.decode("utf-8", "replace").strip()
    except Exception:
      self._ack(client, "Rejected: bad payload")
      return

    if topic == SYNC_TOPIC:
      self._handle_sync(client, payload)
      return
    self._handle_set(client, payload)

  def _handle_sync(self, client, payload: str) -> None:
    try:
      data = json.loads(payload) if payload else {}
    except Exception:
      self._ack(client, "Rejected: bad JSON")
      return
    if not isinstance(data, dict) or data.get("action") != "sync":
      self._ack(client, "Rejected: bad sync")
      return
    self.publish_all(client)
    self._ack(client, "Synced")

  def _handle_set(self, client, payload: str) -> None:
    try:
      data = json.loads(payload)
      if not isinstance(data, dict):
        raise ValueError("not an object")
      key = str(data.get("key", ""))
      value = str(data.get("value", ""))
    except Exception:
      self._ack(client, "Rejected: bad JSON")
      return

    spec = self.enabled.get(key)
    if spec is None:
      self._ack(client, f"Rejected: {key}")
      return
    if not _value_ok(spec, value):
      self._ack(client, f"Rejected: invalid {key}")
      return

    try:
      if spec["kind"] == BOOL:
        self.params.put_bool(key, value == "1", block=True)
      elif spec["kind"] == INT:
        self.params.put(key, int(value), block=True)
      else:
        self.params.put(key, float(value), block=True)
    except Exception as e:
      self._ack(client, f"Rejected: {e}")
      return

    client.publish(PARAM_TOPIC_PREFIX + key, json.dumps({"value": value}), retain=True)
    self._ack(client, f"Set {key}={value}")

  def _ack(self, client, text: str) -> None:
    try:
      client.publish(ACK_TOPIC, json.dumps({"value": text}))
    except Exception as e:
      logger.debug("param ack failed: %s", e)
