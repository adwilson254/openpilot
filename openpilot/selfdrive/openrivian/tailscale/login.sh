#!/usr/bin/env bash
# Apply an optional control plane and one-time auth key, then bring Tailscale up.
set -euo pipefail

ROOT=/data/tailscale
SOCK=/run/tailscale/tailscaled.sock
SERVER_FILE="$ROOT/login_server"
KEY_FILE="$ROOT/auth_key"

[ -x "$ROOT/bin/tailscale" ] || exit 0

args=(--socket="$SOCK" up --accept-dns=false --accept-routes=false --ssh=false --timeout=30s)
if [ -s "$SERVER_FILE" ]; then
  server=$(tr -d '\r\n' < "$SERVER_FILE")
  args+=(--login-server="$server")
fi
if [ -s "$KEY_FILE" ]; then
  args+=(--auth-key="file:$KEY_FILE")
fi

sudo -n "$ROOT/bin/tailscale" "${args[@]}"
status=$?
# The node key stays in Tailscale state. Do not keep the one-time auth key.
rm -f "$KEY_FILE"
exit "$status"
