"""Process-manager gates for the OpenRivian MQTT daemons.

Kept free of cereal and broker imports so the gates can be tested on their own.
"""

SERVICE_DISABLE_KEYS = {
  "mqttd": "OpenRivianBrokerDisabled",
  "cereal2mqtt": "OpenRivianTelemetryDisabled",
}


def openrivian_enabled(started, params, CP) -> bool:
  """Run the MQTT daemons on Rivian, and on other cars only after opt-in.

  Rivian turns the master flag on once so the broker stays available offroad.
  """
  del started
  if getattr(CP, "brand", "") == "rivian":
    if not params.get_bool("OpenRivianEnabled"):
      params.put_bool("OpenRivianEnabled", True)
    return True
  return params.get_bool("OpenRivianEnabled")


def service_enabled(service):
  """Master gate plus the per-service disable flag. An unset flag means enabled."""
  disable_key = SERVICE_DISABLE_KEYS[service]

  def gate(started, params, CP) -> bool:
    if not openrivian_enabled(started, params, CP):
      return False
    return not params.get_bool(disable_key)

  return gate
