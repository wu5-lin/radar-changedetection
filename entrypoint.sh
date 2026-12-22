#!/bin/bash
# Starts radar + changedetection + caddy; if any process dies, stop the rest
# so the platform restarts the whole container instead of serving half-broken.
set -u

mkdir -p /data/changedetection

# --- Freebie Radar on 127.0.0.1:8789 (env like ADMIN_TOKEN/PUSH_CHANNEL pass through) ---
cd /app/radar
PORT=8789 HOST=127.0.0.1 DATABASE_PATH=/data/radar.db \
  node --no-warnings src/server/index.ts &
RADAR_PID=$!

# --- ChangeDetection.io on 127.0.0.1:5000, datastore in persistent /data ---
# USE_X_SETTINGS=1 makes it honor X-Forwarded-Prefix (/cd) from Caddy.
USE_X_SETTINGS=1 changedetection.io -d /data/changedetection -p 5000 -h 127.0.0.1 &
CD_PID=$!

# --- Translation relay on 127.0.0.1:8790 ---
python3 /app/relay.py &
RELAY_PID=$!

# --- Caddy front door on :8788 ---
caddy run --config /etc/caddy/Caddyfile --adapter caddyfile &
CADDY_PID=$!

shutdown() {
  kill "$RADAR_PID" "$CD_PID" "$CADDY_PID" "$RELAY_PID" 2>/dev/null
}
trap shutdown TERM INT

wait -n "$RADAR_PID" "$CD_PID" "$CADDY_PID" "$RELAY_PID"
EXIT_CODE=$?
echo "[entrypoint] a process exited (code $EXIT_CODE), shutting down container" >&2
shutdown
wait
exit "$EXIT_CODE"
