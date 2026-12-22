# Freebie Radar + ChangeDetection.io in ONE container.
# Main port 8788 (Caddy): / -> radar (127.0.0.1:8789), /cd/ -> changedetection (127.0.0.1:5000)
# Persistent data under /data: radar.db (existing, preserved) + changedetection/ datastore.

FROM zichuanlan/freebie-radar:latest AS radar

FROM node:24-bookworm-slim

ENV NODE_ENV=production \
    NODE_OPTIONS="--max-old-space-size=192" \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# python3 + caddy from Debian; curl/ca-certificates needed by radar's fetchers.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3 python3-pip caddy curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Plain requests fetcher only (no Playwright/browser). Pinned version.
RUN pip3 install --no-cache-dir --break-system-packages "changedetection.io==0.71.4"

# Radar app exactly as shipped in its official image (no native deps, libc-agnostic).
COPY --from=radar /app /app/radar

COPY Caddyfile /etc/caddy/Caddyfile
COPY relay.py /app/relay.py
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh && mkdir -p /data/changedetection

EXPOSE 8788
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD curl -fs http://127.0.0.1:8788/health || exit 1

ENTRYPOINT ["/entrypoint.sh"]
