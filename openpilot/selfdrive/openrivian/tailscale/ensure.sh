#!/usr/bin/env bash
# Install and start Tailscale from /data so a branch switch does not remove it.
# Login stays interactive: the comma screen shows the Tailscale QR code.
set -euo pipefail

[ -d /data ] || exit 0
case "$(uname -m)" in
  aarch64|arm64) ;;
  *) exit 0 ;;
esac

VERSION=1.106.6
SHA=76acc25127c51ea02241030e996e986144d8b9e1097140bba84bd37853ed0c28
ROOT=/data/tailscale
ARCHIVE="tailscale_${VERSION}_arm64"
URL="https://pkgs.tailscale.com/stable/${ARCHIVE}.tgz"
SOCK=/run/tailscale/tailscaled.sock

mkdir -p "$ROOT/state" "$ROOT/bin"
chmod 700 "$ROOT/state"
# Skipping Tailscale lasts until the next boot.
rm -f "$ROOT/skipped"

if [ ! -x "$ROOT/bin/tailscaled" ] || [ ! -x "$ROOT/bin/tailscale" ]; then
  tmp=$(mktemp -d "$ROOT/.install.XXXXXX")
  curl --proto '=https' --proto-redir '=https' -fsSL --max-time 180 --retry 2 "$URL" -o "$tmp/tailscale.tgz"
  echo "$SHA  $tmp/tailscale.tgz" | sha256sum -c -
  tar -xzf "$tmp/tailscale.tgz" -C "$tmp" --strip-components=1 "$ARCHIVE/tailscale" "$ARCHIVE/tailscaled"
  install -m 0755 "$tmp/tailscale" "$ROOT/bin/tailscale"
  install -m 0755 "$tmp/tailscaled" "$ROOT/bin/tailscaled"
  rm -rf "$tmp"
fi

cat > "$ROOT/start.sh" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail
ROOT=/data/tailscale
SOCK=/run/tailscale/tailscaled.sock
[ -x "$ROOT/bin/tailscaled" ] || exit 0
if ! pgrep -f "$ROOT/bin/tailscaled" >/dev/null; then
  sudo -n mkdir -p /run/tailscale
  sudo -n "$ROOT/bin/tailscaled" --statedir="$ROOT/state" --socket="$SOCK" --port=41641 >/data/tailscale/tailscaled.log 2>&1 &
  sleep 2
fi
# Ordinary OpenSSH stays in use. Do not change DNS, routes, or enable Tailscale SSH.
# A saved control plane is reused. The auth key is only present during a manual login.
args=(--socket="$SOCK" up --accept-dns=false --accept-routes=false --ssh=false --timeout=20s)
if [ -s "$ROOT/login_server" ]; then
  args+=(--login-server="$(tr -d '\r\n' < "$ROOT/login_server")")
fi
sudo -n "$ROOT/bin/tailscale" "${args[@]}" >/data/tailscale/up.log 2>&1 || true
EOF
chmod 0755 "$ROOT/start.sh"
install -m 0755 "$(dirname "$0")/login.sh" "$ROOT/login.sh"

# Keep the boot hook outside the openpilot checkout so it survives branch switches.
if [ -f /data/continue.sh ] && ! grep -q '/data/tailscale/start.sh' /data/continue.sh; then
  printf '\n# OpenRivian Tailscale\n/data/tailscale/start.sh &\n' >> /data/continue.sh
fi

"$ROOT/start.sh"
