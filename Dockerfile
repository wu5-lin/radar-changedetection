# Freebie Radar + translation relay in ONE container. (ChangeDetection removed 2026-12-24: noise, no value.)
# Main port 8788 (Caddy): / -> radar (127.0.0.1:8789), /tr/ -> relay (127.0.0.1:8790)
# Persistent data under /data: radar.db only.

FROM zichuanlan/freebie-radar:latest@sha256:7c5eb7108c6342581b064c8a8585ac67b50f51a419b8a389090ae3262ab898ba AS radar

FROM node:26-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214

ENV NODE_ENV=production \
    NODE_OPTIONS="--max-old-space-size=192" \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# python3 + caddy from Debian; curl/ca-certificates needed by radar's fetchers.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        python3 python3-pip caddy curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Radar app exactly as shipped in its official image (no native deps, libc-agnostic).
COPY --from=radar /app /app/radar

COPY Caddyfile /etc/caddy/Caddyfile
COPY relay.py /app/relay.py
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 8788
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD curl -fs http://127.0.0.1:8788/health || exit 1

ENTRYPOINT ["/entrypoint.sh"]
