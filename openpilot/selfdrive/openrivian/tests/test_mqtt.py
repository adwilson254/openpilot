import ast
from pathlib import Path
from types import SimpleNamespace

from openpilot.selfdrive.openrivian import cereal2mqtt, mqttd
from openpilot.selfdrive.openrivian.process_gating import openrivian_enabled, service_enabled

OPENRIVIAN = Path(__file__).resolve().parents[1]


class FakeParams:
  def __init__(self, values=None):
    self.values = dict(values or {})

  def get_bool(self, key):
    return bool(self.values.get(key, False))

  def put_bool(self, key, val):
    self.values[key] = bool(val)


class FakeClient:
  def __init__(self):
    self.published = []

  def publish(self, topic, payload, retain=False):
    self.published.append((topic, payload, retain))


def test_rivian_enables_mqtt_and_records_the_flag():
  params = FakeParams()
  assert openrivian_enabled(False, params, SimpleNamespace(brand="rivian"))
  assert params.get_bool("OpenRivianEnabled")


def test_other_brands_stay_off_until_opt_in():
  params = FakeParams()
  assert not openrivian_enabled(True, params, SimpleNamespace(brand="toyota"))
  params.values["OpenRivianEnabled"] = True
  assert openrivian_enabled(True, params, SimpleNamespace(brand="toyota"))


def test_service_disable_flag_stops_only_that_daemon():
  params = FakeParams({"OpenRivianEnabled": True, "OpenRivianBrokerDisabled": True})
  car = SimpleNamespace(brand="toyota")
  assert not service_enabled("mqttd")(True, params, car)
  assert service_enabled("cereal2mqtt")(True, params, car)


def test_broker_listens_on_localhost_and_tailscale_only():
  listeners = mqttd.broker_listeners("100.64.0.8")
  binds = {item["bind"] for item in listeners.values()}
  assert binds == {"127.0.0.1:1883", "100.64.0.8:1883"}
  assert "0.0.0.0:1883" not in binds


def test_broker_stays_on_localhost_without_tailscale():
  listeners = mqttd.broker_listeners(None)
  assert listeners["default"]["bind"] == "127.0.0.1:1883"
  assert [item["bind"] for item in listeners.values()] == ["127.0.0.1:1883"]


def test_tailscale_address_parser():
  def run(*_args, **_kwargs):
    return SimpleNamespace(returncode=0, stdout="7: tailscale0    inet 100.96.123.103/32 scope global tailscale0\n")

  assert mqttd.tailscale_ipv4(run) == "100.96.123.103"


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


def test_mqtt_daemons_nice_only_inside_main():
  for name in ("mqttd.py", "cereal2mqtt.py"):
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
