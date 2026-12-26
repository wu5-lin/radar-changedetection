#!/bin/bash
# Starts radar + relay + caddy; if any process dies, stop the rest
# so the platform restarts the whole container instead of serving half-broken.
set -u

relay_token="${TRANSLATE_TOKEN:-}"
unset TRANSLATE_TOKEN

# --- Freebie Radar on 127.0.0.1:8789 (env like ADMIN_TOKEN/PUSH_CHANNEL pass through) ---
cd /app/radar
PORT=8789 HOST=127.0.0.1 DATABASE_PATH=/data/radar.db \
  node --no-warnings src/server/index.ts &
RADAR_PID=$!

# --- Translation relay on 127.0.0.1:8790 ---
(unset ADMIN_TOKEN PUSH_CHANNEL; export TRANSLATE_TOKEN="$relay_token"; exec python3 /app/relay.py) &
RELAY_PID=$!
unset relay_token

# --- Caddy front door on :8788 ---
caddy run --config /etc/caddy/Caddyfile --adapter caddyfile &
CADDY_PID=$!

shutdown() {
  kill "$RADAR_PID" "$CADDY_PID" "$RELAY_PID" 2>/dev/null
}
trap shutdown TERM INT

wait -n "$RADAR_PID" "$CADDY_PID" "$RELAY_PID"
EXIT_CODE=$?
echo "[entrypoint] a process exited (code $EXIT_CODE), shutting down container" >&2
shutdown
wait
exit "$EXIT_CODE"
