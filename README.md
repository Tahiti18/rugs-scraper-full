# rugs-scraper (FULL)
Scraper + health server + backfill for rugg.fun Crash.

## Services
- **Scraper** (Playwright headless) — records WebSocket & XHR, extracts rounds
- **Health server** (FastAPI) — /healthz /readyz /stats /metrics (Prometheus)
- **Backfill** — re-extract rounds from `raw_events`

## Deploy on Railway
1) Create a new service from this folder (Dockerfile).
2) Variables:
   - `DATABASE_URL` = Postgres (public/TCP) — include `?sslmode=require`.
   - `GAME_URL` (optional) = default `https://rugg.fun/crash`.
3) Start command (default via Dockerfile): `python -m src.start`
   - Runs **scraper + health server** together.
4) Open the service URL:
   - `/healthz` — JSON health
   - `/readyz` — ready when traffic seen
   - `/stats` — counters
   - `/metrics` — Prometheus text

## Backfill tool
Run once (separate job or local):
```
python -m src.backfill_from_raw --since-hours 24 --limit 100000
# env: DATABASE_URL=...
```
Use `--dry-run` to preview.

## Database
- `rounds`: (round_id, timestamp, bust_multiplier, server_seed_hash, client_seed, nonce)
- `raw_events`: (ts, kind, direction, url, payload JSONB)

If payload keys change on the site, everything is still captured in `raw_events`. Update `maybe_round()` and run backfill.
