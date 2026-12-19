# CLAUDE.md — Lanka Agri Advisor

> Read this file first, every session. It tells you what this project is, the rules you must follow, and where the detailed specs live.

## 1. What we are building

A **location-specific farming advisor for Sri Lanka**, delivered as a **mobile-first web dashboard (PWA)** and an **Android app**, available in **Sinhala, Tamil and English**.

A farmer opens the app, picks their location (GPS or district → DS division), and sees **data for their own place**:

1. **Now** — local weather forecast, rain/heat alerts, extreme-weather warnings.
2. **This season** — which crops suit their agro-ecological zone this Maha or Yala, adjusted for this season's rainfall outlook, with a risk level and plain-language reasons.
3. **Fertilizer** — official Department of Agriculture (DOA) recommendations for their crop, zone, irrigation type and (optionally) soil-test values.
4. **Money** — cost of cultivation, a likely income/profit **range**, break-even yield, market price trends, and how much land is already planned for each crop this season.
5. **Farmer reports** — farmers can record what they planted, harvested and sold (and at what price). This builds a private farm record for them and, aggregated and anonymised, a farm-level dataset for the project.

Everything (data and models) is refreshed automatically: weather and prices daily, slow datasets each season, and the model is **retrained every season (~6 months: before Maha and before Yala)** behind a quality gate.

Working name: `lanka-agri` (rename freely). Note: Dialog's "Govi Mithuru" is an existing farmer advisory service in Sri Lanka — study it, don't copy its name or branding.

## 2. Spec documents (read the relevant one before working on an area)

| File | Covers |
|---|---|
| `docs/01_DATA_SOURCES.md` | Every dataset: what, where, format, granularity, coverage, access, update frequency, known gaps |
| `docs/02_DATA_GAPS_AND_CREATION.md` | How to fill missing/incomplete data and create derived datasets (incl. news/report scraping), with honesty rules |
| `docs/03_DATA_PIPELINE.md` | Ingestion → cleaning → location table → validation → storage; folder layout; per-source scripts |
| `docs/04_DATABASE_SCHEMA.md` | PostgreSQL + PostGIS tables, keys, provenance columns |
| `docs/05_MODELS.md` | Suitability rules, yield/risk model, weather scenarios, price seasonality, economics, evaluation |
| `docs/06_BACKEND_API.md` | FastAPI service, endpoints, precomputation, auth |
| `docs/07_WEB_DASHBOARD.md` | Next.js PWA: screens, UX, i18n, offline, admin console |
| `docs/08_MOBILE_APP.md` | Android app (Capacitor wrapper of the PWA), push alerts, offline report queue, Play Store |
| `docs/09_FARMER_DATA_AND_PRIVACY.md` | Crowdsourced farmer reports, Sri Lanka PDPA compliance, data quality & anti-manipulation |
| `docs/10_AUTOMATION_AND_RETRAINING.md` | Schedules, jobs, monitoring, seasonal retraining with a promotion gate, rollback |
| `docs/11_ROADMAP.md` | Phased build plan with concrete tasks and acceptance criteria — **work from this** |
| `docs/12_RISKS_AND_CHALLENGES.md` | Every known challenge and how it is handled |

## 3. Non-negotiable rules

### Data honesty
1. **Never fabricate data.** If a value is not available from a source and cannot be estimated with a documented method, leave it null and show "not available" in the UI.
2. **Every stored row carries provenance**: `source_id`, `source_url` (or file), `retrieved_at`, and for derived values `is_estimated` (bool) + `estimation_method` (text). See `docs/02`.
3. **Never train a model on estimated labels** (e.g. imputed yields). Estimated *features* are allowed only if flagged and the model is tested with and without them.
4. **Synthetic/mock data is for tests and UI development only.** It lives in `fixtures/` and must never reach the production database or model training.
5. **Fertilizer advice comes only from the verified DOA table** (`fertilizer_recommendations` with `verified_by` set). If no verified row exists for a crop/zone, show "Ask your Agriculture Instructor / Agrarian Service Centre" — never generate a rate.
6. Show an **"as of" date** next to every number in the UI.

### Advice safety
7. Never present a single "best crop". Show several suitable crops with ranges (p10/p50/p90), risk level and reasons. (Reason: herding — if everyone plants the same crop, prices crash.)
8. Market prices are central-market (Pettah, Dambulla, etc.) prices, not farm-gate prices. Label them clearly; farm-gate estimates must be marked as estimates.
9. No confident point forecasts for prices. Show historical seasonal patterns and ranges.
10. All advice screens carry a short note: guidance only; confirm with the local Agriculture Instructor.

### Privacy (Sri Lanka Personal Data Protection Act No. 9 of 2022, as amended by Act No. 22 of 2025 — core obligations in force from 1 January 2027)
11. Collect the minimum: location at DS / GN division, never exact GPS stored for reports.
12. Contact details (phone) stored separately from farm data; analytics use pseudonymous IDs.
13. Publish only aggregates with **k ≥ 5** independent reporters.
14. Explicit, plain-language consent in all three languages before any report is stored. Never sell data.
15. See `docs/09` before touching anything that stores user data.

### Engineering
16. Python ≥ 3.11 for data/ML/API; TypeScript for web/mobile. Type hints everywhere; `ruff` + `mypy` (Python), `eslint` + `tsc --strict` (TS).
17. Every ingestion script is idempotent, caches raw downloads under `data/raw/<source>/<date>/`, and never overwrites raw files.
18. Every pipeline step has validation checks (row counts, ranges, uniqueness). A failed check stops the step and raises an alert; the app keeps serving the last good data.
19. Scrape politely: identify a user agent with contact email, ≥ 2 s between requests, respect robots.txt and site terms, cache everything. If a site blocks or forbids scraping, stop and record it in `docs/01` as "manual download / request access".
20. All user-facing strings go through i18n (`si`, `ta`, `en`). No hard-coded UI text.
21. Units shown to farmers: acres, kg, bushels for paddy where common, Rs. Store SI units internally (ha, kg, mm, °C) and convert at the edge.
22. Write tests for every cleaner/parser using a saved sample of the real source file.

### How to work
- Work **phase by phase** from `docs/11_ROADMAP.md`. Finish a phase's acceptance criteria before starting the next.
- Before relying on any URL in `docs/01`, **verify it still works**; government sites move files. Update the doc when something changed.
- When a source needs a login, an API key, a formal data request, or payment, **stop and tell the human** what is needed. Don't work around it.
- Ask the human before: deleting data, changing the database schema in production, publishing the app, sending any message or email, or anything that costs money.
- Keep `docs/` up to date when you change a decision. Add a line to `docs/DECISIONS.md` (create it) for every non-trivial decision: date, decision, reason.

## 4. Tech stack (default choices — change only with a recorded decision)

| Layer | Choice |
|---|---|
| Data processing | Python: pandas / polars, GeoPandas, shapely, xarray + netCDF4 / rioxarray, pdfplumber + camelot, httpx, beautifulsoup4, pandera (validation) |
| Storage | PostgreSQL 16 + PostGIS (Supabase or self-hosted via Docker); Parquet files for large raw/processed grids |
| ML | scikit-learn, LightGBM, statsmodels, SHAP; MLflow (or a simple file-based model registry) |
| Orchestration | GitHub Actions cron to start; Prefect when jobs grow |
| API | FastAPI + SQLAlchemy 2 + Pydantic v2; Redis (optional) for caching |
| Web | Next.js (App Router) + TypeScript + Tailwind; PWA (service worker, IndexedDB); next-intl; Leaflet (maps); Recharts or ECharts |
| Mobile | Capacitor wrapping the PWA for Android (Play Store), Firebase Cloud Messaging for push |
| Auth | Phone OTP (Supabase Auth or Firebase Auth) with a Sri Lankan SMS provider — costs money, ask first |
| Hosting | Vercel (web), Render/Fly.io/Railway (API + jobs), Supabase (DB) |
| Fonts | Noto Sans Sinhala, Noto Sans Tamil, Noto Sans |

## 5. Repository layout

```
lanka-agri/
├── CLAUDE.md
├── docs/                      # specs (this folder) + DECISIONS.md
├── data/                      # git-ignored
│   ├── raw/<source>/<YYYY-MM-DD>/   # untouched downloads
│   ├── interim/               # parsed but not validated
│   ├── processed/             # validated, ready to load
│   └── manual/                # hand-entered & reviewed tables (CSV, version-controlled copy in reference/)
├── reference/                 # small version-controlled lookup tables (districts, crops, aliases, seasons, fertilizer CSV)
├── fixtures/                  # synthetic data for tests/UI ONLY
├── pipelines/                 # Python package `agri_pipelines`
│   ├── sources/               # one module per source: download + parse
│   ├── clean/                 # standardise names, units, seasons
│   ├── geo/                   # location table, spatial joins
│   ├── gapfill/               # documented estimation methods
│   ├── events/                # news/report extraction of extreme events
│   ├── validate/              # pandera schemas & checks
│   ├── load/                  # write to Postgres
│   └── cli.py                 # `agri run <source>` etc.
├── ml/                        # features, training, evaluation, registry, precompute
├── api/                       # FastAPI app
├── web/                       # Next.js PWA (also the admin console under /admin)
├── mobile/                    # Capacitor Android project
├── infra/                     # docker-compose, Dockerfiles, GitHub Actions workflows
└── tests/
```

## 6. Pilot scope (Phase 1–4)

- **Crops (5):** Paddy, Maize, Big onion, Green chilli, Beans. (Configurable in `reference/crops.csv`.)
- **Districts (3):** Anuradhapura (dry zone), Matale (intermediate zone), Badulla (up-country/intermediate). Configurable.
- Data pipelines should still ingest **all 25 districts** where it's cheap (weather, DCS tables, prices), so scaling up later is only a config change.

## 7. Glossary

- **Maha**: main cultivation season, roughly Sept/Oct → Feb/Mar (north-east monsoon). Season ID format: `2025-26-MAHA` (starting year–ending year).
- **Yala**: secondary season, roughly Apr/May → Aug/Sept (south-west monsoon). Season ID: `2026-YALA`.
- **AEZ**: agro-ecological zone/region (DOA map). Zones grouped into Wet (W), Intermediate (I), Dry (D), each split Low-country (L), Mid-country (M), Up-country (U), e.g. `DL1b`.
- **DS division**: Divisional Secretariat division (admin level 3, ~330 nationally). **GN division**: Grama Niladhari division (level 4).
- **DOA**: Department of Agriculture. **DCS**: Department of Census and Statistics. **CBSL**: Central Bank of Sri Lanka. **HARTI**: Hector Kobbekaduwa Agrarian Research and Training Institute. **DMC**: Disaster Management Centre. **Met Dept**: Department of Meteorology.
- **TSP / MOP / Urea**: triple super phosphate / muriate of potash / urea fertilizers.
