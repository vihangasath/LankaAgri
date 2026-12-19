# Lanka Agri Advisor

Location-specific farming advisor for Sri Lanka (si / ta / en). Read `CLAUDE.md` first, then `docs/11_ROADMAP.md`.

## Quick start

```bash
uv venv --python 3.12 && uv pip install -e ".[dev]" numpy
.venv/bin/pytest -q                                  # 40 tests
.venv/bin/agri sources                               # sources + last run
.venv/bin/agri run enso_oni                          # downloads to data/raw/, validates, writes data/processed/
.venv/bin/agri run openmeteo_archive --lat 8.31 --lon 80.40 --name anuradhapura --from 2024-01-01 --to 2024-12-31
.venv/bin/agri validate-reference

# API (port 8000) and web (any free port)
.venv/bin/uvicorn api.main:app --port 8000
cd web && npm install && PORT=3200 NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev

# Postgres + PostGIS (schema in infra/sql/001_init.sql)
docker compose -f infra/docker-compose.yml up -d
```

Copy `.env.example` to `.env` and set `AGRI_USER_AGENT` to include a real contact email before scraping anything.

## Status (see docs/DECISIONS.md for details)

| Area | State |
|---|---|
| Repo, tooling, CI | done |
| Reference tables | districts, crops, seasons done; fertilizer / calendar / suitability / requirements **empty until verified by a person** |
| Pipelines | Open-Meteo archive + forecast, ONI, HDX locations (339 DS divisions), DCS paddy stats (2015-16 Maha onward) with tests; CBSL prices **blocked (403) - manual drop-folder skeleton only**; CHIRPS, DOA/HARTI sources not started |
| DB | schema runs on Postgres 16 + PostGIS (51 tables); loaders for reference, crop stats and ONI are idempotent |
| Models | L1 rules, L3, L4, B0 + yield-anomaly evaluation harness, promotion gate and registry (tested on synthetic data only). **No model is live.** Needs full weather history; first partial run was rejected by the gate |
| Farmer reports | validation, unit conversion, consent gate, outlier QA, k>=5 aggregation: code + DB tests; **no auth, no UI, no scheduler**; privacy/consent texts are unreviewed drafts |
| API | locations, forecast, weather history + season progress, crop detail with district history, fertilizer (verified-only), community prices; economics/prices stubs; no auth |
| Web | simple placeholder UI, 3 languages; awaiting template |
| Mobile | Capacitor config scaffold only |
