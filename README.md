# radar-changedetection

Merged single-container image: [Freebie Radar](https://github.com/ZiChuanLan/freebie-radar)
+ [ChangeDetection.io](https://github.com/dgtlmoon/changedetection.io), fronted by Caddy.

- Port `8788`: `/` → Freebie Radar, `/cd/` → ChangeDetection.io
- Persistent volume `/data`: `radar.db` + `changedetection/` datastore
- Env passthrough to radar: `ADMIN_TOKEN`, `PUSH_CHANNEL`, etc.
- ChangeDetection pinned `0.71.4`, plain requests fetcher (no Playwright)

Built by GitHub Actions and published to GHCR as
`ghcr.io/<owner>/radar-changedetection:latest`.
