"""Read Tailscale login state without importing the UI."""

import json
import subprocess
from pathlib import Path

TAILSCALE = Path("/data/tailscale/bin/tailscale")
SOCKET = "/run/tailscale/tailscaled.sock"


def read_status(run=subprocess.run) -> dict:
  if not TAILSCALE.is_file():
    return {"BackendState": "NoDaemon", "AuthURL": ""}
  try:
    proc = run(
      [str(TAILSCALE), f"--socket={SOCKET}", "status", "--json"],
      check=False, capture_output=True, text=True, timeout=5,
    )
  except (OSError, subprocess.TimeoutExpired):
    return {"BackendState": "NoDaemon", "AuthURL": ""}
  if proc.returncode != 0 or not proc.stdout.strip():
    return {"BackendState": "NoDaemon", "AuthURL": ""}
  try:
    data = json.loads(proc.stdout)
  except json.JSONDecodeError:
    return {"BackendState": "NoDaemon", "AuthURL": ""}
  return {
    "BackendState": data.get("BackendState") or "",
    "AuthURL": data.get("AuthURL") or "",
  }


def valid_control_plane(url: str) -> bool:
  url = url.strip()
  return url.startswith("https://") and " " not in url and len(url) < 200


def valid_token(token: str) -> bool:
  token = token.strip()
  return 8 <= len(token) <= 200 and all(ch.isalnum() or ch in "-_" for ch in token)


def login_url(status: dict | None = None) -> str:
  status = read_status() if status is None else status
  if status.get("BackendState") == "Running":
    return ""
  return status.get("AuthURL") or ""
