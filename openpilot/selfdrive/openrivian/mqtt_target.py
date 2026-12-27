"""Resolve the MQTT broker address for this comma.

The default broker is the Tailscale device named EVPlay. Other builds can set
OpenRivianMqttHost to a hostname or address, and OpenRivianMqttPort if needed.
"""
import json
import subprocess
from pathlib import Path

DEFAULT_PEER = "evplay"
DEFAULT_PORT = 1883
TAILSCALE = Path("/data/tailscale/bin/tailscale")
SOCKET = "/run/tailscale/tailscaled.sock"


def _param_text(params, key: str) -> str:
  value = params.get(key)
  if value is None:
    return ""
  if isinstance(value, bytes):
    return value.decode("utf-8", errors="ignore").strip()
  return str(value).strip()


def tailscale_peer_ip(peer_name: str = DEFAULT_PEER, run=subprocess.run) -> str | None:
  """Return the Tailscale IPv4 address of a peer, matching HostName case-insensitively."""
  if run is subprocess.run and not TAILSCALE.is_file():
    return None
  try:
    proc = run(
      [str(TAILSCALE), f"--socket={SOCKET}", "status", "--json"],
      check=False, capture_output=True, text=True, timeout=5,
    )
  except (OSError, subprocess.TimeoutExpired):
    return None
  if proc.returncode != 0 or not proc.stdout.strip():
    return None
  try:
    data = json.loads(proc.stdout)
  except json.JSONDecodeError:
    return None
  want = peer_name.strip().lower()
  for peer in (data.get("Peer") or {}).values():
    host = str(peer.get("HostName") or "").strip().lower()
    dns = str(peer.get("DNSName") or "").strip().lower().rstrip(".")
    if host != want and not dns.startswith(want + "."):
      continue
    for addr in peer.get("TailscaleIPs") or []:
      if ":" not in str(addr):
        return str(addr)
  return None


def broker_target(params, run=subprocess.run) -> tuple[str, int]:
  host = _param_text(params, "OpenRivianMqttHost")
  port_text = _param_text(params, "OpenRivianMqttPort")
  try:
    port = int(port_text) if port_text else DEFAULT_PORT
  except ValueError:
    port = DEFAULT_PORT
  if host:
    return host, port
  peer = tailscale_peer_ip(DEFAULT_PEER, run=run)
  return (peer or DEFAULT_PEER), port
