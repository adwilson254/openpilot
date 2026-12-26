"""In-memory MQTT broker for OpenRivian telemetry.

The broker listens on localhost for the on-device publisher, and on the Tailscale
address when that interface is up. It does not listen on the car Wi-Fi address.
"""
import asyncio
import logging
import os
import re
import subprocess
import sys
import time

try:
  from amqtt.broker import Broker
except ImportError:
  Broker = None

MQTT_PORT = 1883
TAILSCALE_IFACE = "tailscale0"
logger = logging.getLogger("openrivian.mqttd")


def tailscale_ipv4(run=subprocess.run) -> str | None:
  """Return the Tailscale IPv4 address, or None when the interface is down."""
  try:
    proc = run(
      ["ip", "-4", "-o", "addr", "show", "dev", TAILSCALE_IFACE],
      check=False, capture_output=True, text=True, timeout=2,
    )
  except (OSError, subprocess.TimeoutExpired):
    return None
  if proc.returncode != 0:
    return None
  match = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", proc.stdout or "")
  return match.group(1) if match else None


def broker_listeners(tailscale_ip: str | None) -> dict:
  # amqtt requires the primary listener to be named "default".
  listeners = {
    "default": {
      "type": "tcp",
      "bind": f"127.0.0.1:{MQTT_PORT}",
      "max_connections": 32,
    },
  }
  if tailscale_ip:
    listeners["tailscale"] = {
      "type": "tcp",
      "bind": f"{tailscale_ip}:{MQTT_PORT}",
      "max_connections": 32,
    }
  return listeners


def broker_config(tailscale_ip: str | None) -> dict:
  return {
    "listeners": broker_listeners(tailscale_ip),
    "plugins": {
      "amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True},
    },
  }


def _idle_forever(reason: str) -> None:
  # Exiting would make the manager restart this process. The gaps where it is
  # not running raise processNotRunning and block engagement.
  logger.error("%s -- idling", reason)
  while True:
    time.sleep(60)


async def run_broker() -> None:
  logging.basicConfig(level=logging.WARNING)
  logging.getLogger("amqtt").setLevel(logging.WARNING)

  tailscale_ip = tailscale_ipv4()
  logger.warning("starting OpenRivian MQTT broker on localhost%s",
                 f" and {tailscale_ip}" if tailscale_ip else "")
  broker = Broker(broker_config(tailscale_ip))
  await broker.start()
  try:
    await asyncio.Event().wait()
  except asyncio.CancelledError:
    pass
  finally:
    await broker.shutdown()


def main() -> None:
  # Nice only this child. A module-level nice() would demote the manager and
  # every driving process it starts.
  try:
    os.nice(19)
  except Exception:
    pass

  if Broker is None:
    _idle_forever("amqtt is not installed; MQTT broker unavailable")

  try:
    asyncio.run(run_broker())
  except KeyboardInterrupt:
    sys.exit(0)


if __name__ == "__main__":
  main()
