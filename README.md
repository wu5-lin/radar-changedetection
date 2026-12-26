# radar-changedetection

This image serves [Freebie Radar](https://github.com/ZiChuanLan/freebie-radar)
and a translation relay via Caddy on port 8788. ChangeDetection is no longer bundled.
Keep the listener behind HTTPS. Mount /data for radar.db and set ADMIN_TOKEN
through the hosting platform's secret store.

## Upgrading

- Public RSS at `/tr/radar-zh.xml` translates public titles using Google.
  The feed is cached for two minutes and up to 1,024 titles stay in memory.
  Untranslated titles are returned when the translation budget runs out.
- Arbitrary translation at `GET /tr/translate?q=TEXT` requires a dedicated
  TRANSLATE_TOKEN (at least 32 random printable ASCII characters, e.g. generated
  locally with `openssl rand -hex 32`). Set it as a deployment secret before
  upgrading clients. Send `Authorization: Bearer <token>` over HTTPS from a
  trusted client. Never put the secret in URLs or browser bundles. Missing
  configuration disables this route (503). Invalid credentials return 401.
- Do not submit confidential text. Queries can appear in upstream proxy logs
  and non-Chinese text goes to Google. The relay no longer saves queries.
  Existing /data/translate-cache.json files are ignored. Review retention
  requirements before removing any old cache from the persistent volume.
- Per instance, 30 authenticated requests and 120 RSS reads per minute are
  allowed, with four active jobs total. Also limit traffic at the public edge.

Run `python3 -m unittest test_relay` for offline tests. Main builds publish
to GHCR using both the commit SHA and latest. Deploy by immutable digest.
