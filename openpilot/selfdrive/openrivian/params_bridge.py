"""Allowlisted MQTT access to a few comma Params.

The EV Play broker has no password, so this bridge writes only keys that
exist on this fork. MQTT names stay the names the OpenRivian app sends.
"""
import json
import logging

logger = logging.getLogger("openrivian.params_bridge")

SET_TOPIC = "openrivian/comma/set_param"
SYNC_TOPIC = "openrivian/comma/sync_params"
ACK_TOPIC = "openrivian/comma/param_ack"
PARAM_TOPIC_PREFIX = "openrivian/comma/params/"

# MQTT name -> param key on this fork, value kind, and accepted integers.
# Bool keys accept only "0" and "1".
# Ranges follow this fork's settings UI, not the narrower sample in the app spec.
ALLOWLIST = {
  "LongitudinalPersonality": {"param": "LongitudinalPersonality", "kind": "int", "values": (0, 1, 2)},
  "MadsEnabled": {"param": "Mads", "kind": "bool"},
  "AutoLaneChangeTimer": {"param": "AutoLaneChangeTimer", "kind": "int", "min": -1, "max": 5},
  "DisengageOnAccelerator": {"param": "DisengageOnAccelerator", "kind": "bool"},
  "QuietDrive": {"param": "QuietMode", "kind": "bool"},
  "SpeedLimitControlPolicy": {"param": "SpeedLimitPolicy", "kind": "int", "values": (0, 1, 2, 3, 4)},
  "SpeedLimitValueOffset": {"param": "SpeedLimitValueOffset", "kind": "int", "min": -30, "max": 30},
}

# Present in the app spec, absent from this fork's Params keys.
UNSUPPORTED = {
  "ExperimentalMode": "ExperimentalMode is not a param on this fork",
  "DynamicExperimentalControl": "DynamicExperimentalControl is not a param on this fork",
  "TurnVisionControl": "TurnVisionControl is not a param on this fork",
  "TurnSpeedControl": "TurnSpeedControl is not a param on this fork",
}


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


def _value_ok(spec, value: str) -> bool:
  if spec["kind"] == "bool":
    return value in ("0", "1")
  parsed = _parse_int(value)
  if parsed is None:
    return False
  if "values" in spec:
    return parsed in spec["values"]
  return spec["min"] <= parsed <= spec["max"]


def _as_text(raw) -> str | None:
  if raw is None:
    return None
  if isinstance(raw, bool):
    return "1" if raw else "0"
  if isinstance(raw, (bytes, bytearray)):
    return raw.decode("utf-8", "replace")
  return str(raw)


class ParamsBridge:
  def __init__(self, params):
    self.params = params
    self.enabled = self._verified_keys()

  def _verified_keys(self) -> dict:
    enabled = {}
    for mqtt_key, spec in ALLOWLIST.items():
      try:
        self.params.check_key(spec["param"])
      except Exception as e:
        logger.error("param %s is not writable on this fork: %s", spec["param"], e)
        continue
      enabled[mqtt_key] = spec
    return enabled

  def publish_all(self, client) -> None:
    for mqtt_key, spec in self.enabled.items():
      try:
        text = _as_text(self.params.get(spec["param"], return_default=True))
      except Exception as e:
        logger.debug("param read failed for %s: %s", mqtt_key, e)
        continue
      if text is None:
        continue
      client.publish(PARAM_TOPIC_PREFIX + mqtt_key, json.dumps({"value": text}), retain=True)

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

    if key in UNSUPPORTED:
      self._ack(client, f"Rejected: {UNSUPPORTED[key]}")
      return

    spec = self.enabled.get(key)
    if spec is None:
      self._ack(client, f"Rejected: {key}")
      return
    if not _value_ok(spec, value):
      self._ack(client, f"Rejected: invalid {key}")
      return

    try:
      if spec["kind"] == "bool":
        self.params.put_bool(spec["param"], value == "1", block=True)
      else:
        self.params.put(spec["param"], int(value), block=True)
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
