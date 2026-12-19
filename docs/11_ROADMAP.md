# 11 — Roadmap (work from this file)

> Build phase by phase. Each phase ends with acceptance criteria — don't start the next phase until they pass (except Phase 0 requests, which run in the background). Pilot: 5 crops (Paddy, Maize, Big onion, Green chilli, Beans) × 3 districts (Anuradhapura, Matale, Badulla); ingest all 25 districts where cheap.

---

## Phase 0 — Setup & access (week 1–2)

**Tasks**
- [~] Create monorepo (done), Python project with uv (done), CI workflow written but never run (no git repo yet); pre-commit hooks NOT set up.
- [x] `docker-compose` with Postgres 16 + PostGIS written; not started or tested (Docker was not running). — started; schema loaded cleanly into PostGIS 3.4 (51 tables)
- [x] `docs/DECISIONS.md` created.
- [~] Verify every URL in `docs/01` — checked, see docs/URL_STATUS.md; 6 need follow-up; docs/01 status column not yet edited.
- [ ] Human: create Copernicus CDS account + API key; store in `.env` (never commit).
- [ ] Human: send data requests (templates below) to Met Dept, DOA NRMC, DOA SEPC, DCS, HARTI.
- [ ] Human: find an agronomist / DOA officer advisor and 2–3 native-speaker reviewers (Sinhala, Tamil).
- [~] Reference tables (partial - see reference/README.md): `reference/crops.csv`, `crop_aliases.csv`, `commodity_aliases.csv`, `seasons.csv` (1979 → 2030), `admin_aliases.csv` (seeded from HDX gazetteer).

**Acceptance**: repo builds in CI; DB up locally; URL statuses updated; requests sent (dates logged in DECISIONS.md).

### Data request template (adapt per agency)
> Subject: Request for agricultural/meteorological data for a non-commercial farmer advisory project
>
> Dear Sir/Madam,
> I am developing a free, non-commercial mobile advisory tool to help Sri Lankan farmers with location-specific weather, crop and fertilizer information, based on official sources. I would be grateful for access to: **[dataset, years, format — e.g. daily rainfall, maximum/minimum temperature and humidity for all stations, 1981–present, in CSV/Excel]**. The data will be used only for this purpose, the Department will be credited as the source in the app, and I am happy to share the results with the Department.
> Kind regards, [name, affiliation, phone, email]

---

## Phase 1 — Data foundation (weeks 2–6)

**1.1 Location table**
- [~] Download HDX admin boundaries; load provinces, districts, DS divisions, GN divisions with P-codes & names (si/ta/en where available). — provinces, districts, 339 DS divisions loaded (HDX P-codes); GN divisions NOT loaded
- [ ] AEZ layer: shapefile from NRMC if received, else digitise (`docs/02` §B2). Interim: assign zone_group by district majority and mark `is_estimated`.
- [ ] DEM + SoilGrids zonal stats; grid-cell weights for CHIRPS & ERA5-Land.
- **Accept**: every DS division has district, AEZ (or interim), elevation, ≥ 1 grid cell; counts match gazetteer.

**1.2 Weather history**
- [~] `openmeteo_archive` for all DS-division centroids, 1981 → today (start here). — ingest command + 429 backoff done; full download is rate-limited and was only partly run (Matale/district points); not all 339 divisions
- [ ] `chirps` daily rainfall zonal means, 1981 → latest.
- [ ] `era5land` (or keep Open-Meteo) for temp/RH/ET0/radiation.
- [~] `enso_oni`, `iod_dmi`. — ONI done (922 rows); IOD DMI not done
- [~] Season features for all DS divisions × all seasons (`docs/02` §A5). — feature code + tests done; computed only for downloaded locations
- [ ] Cross-check: CHIRPS vs Open-Meteo rainfall monthly correlation per district; DCS abstract station monthly totals vs grid cell.
- **Accept**: zero missing days in base layer; validation report shows plausible agreement (document numbers); season features table complete.

**1.3 Crop statistics**
- [~] `dcs_paddy` all seasons & districts (by irrigation type). — 2015-16 Maha onward parsed (2100 rows, all irrigation = 'all' + coverage notes); 21 older seasons unparsed (garbled digits)
- [ ] `dcs_seasonal_crops` for pilot crops; `datagovlk`/`fewsnet` to fill.
- [ ] `agrimin_cpp` latest year.
- **Accept**: paddy series complete for all districts where published; pilot-crop coverage table (crop × district × season) produced, gaps listed.

**1.4 Reference knowledge (manual, verified)**
- [ ] Fertilizer recommendations for pilot crops (RRDI rice tables incl. soil-test P/K tables; SSFR maize; latest DOA recs for big onion, chilli, beans). Two-person verification.
- [ ] Crop calendar, suitability by AEZ, crop requirements (DOA first, ECOCROP fallback).
- [ ] Advisor reviews these tables.
- **Accept**: every pilot crop has verified fertilizer rows for each pilot district's zone, or an explicit "not available" decision.

**1.5 Prices & costs**
- [~] `cbsl_daily_prices` 2010 → today (parsers per layout era, tests per era). — BLOCKED: site returns 403 to automated access; manual-drop skeleton only, no parser (needs sample PDFs)
- [ ] `dcs_ccpi` monthly.
- [ ] `doa_coc` pilot crops × available districts × latest 2–4 seasons; adjust to current prices.
- [ ] Input prices (fertilizer bags, wage) current month.
- **Accept**: price series for pilot commodities at Dambulla & Pettah with < 5 % estimated days; cost table for each pilot crop (or explicit gap).

**1.6 Pipeline & validation infrastructure**
- [~] pandera schemas, `ops.pipeline_runs`, freshness checks, CLI.
- **Accept**: `agri run-all --cadence daily` runs end-to-end locally and in CI (with sample data).

---

## Phase 2 — Basic dashboard (rules only) (weeks 6–10)

- [~] FastAPI with locations, weather (forecast + history + season progress), crops (L1 rules), fertilizer, prices (latest + series), summary endpoint, precompute job. — locations, forecast, history, season-progress, crop detail, fertilizer(verified-only), community prices; economics/prices still stubs; no OTP auth
- [~] Next.js PWA: onboarding, home, crops list, crop detail (overview + fertilizer + calendar), weather, prices, settings. si/ta/en. — simple placeholder UI only (district/division, forecast, crops list/detail); awaiting template; no PWA/offline
- [ ] Offline caching, "as of" + source on every number, disclaimer.
- [ ] Deploy: API (Render/Fly), DB (Supabase), web (Vercel). Daily jobs in GitHub Actions.
- [ ] Native-speaker review of all text; advisor review of advice for 10 DS divisions.
- **Accept**: Lighthouse mobile performance ≥ 85, accessibility ≥ 95; E2E tests pass on Slow 3G in all languages; advisor sign-off; daily data jobs running for 7 consecutive days without manual fixes.

---

## Phase 3 — Yield / risk model (weeks 10–14)

- [ ] Paddy model first (by irrigation type), then pilot crops with enough data.
- [~] Baselines, rolling-origin evaluation, scenarios, risk levels, SHAP reasons, registry. — baselines, rolling-origin, quantile model, gate and registry written and unit-tested on synthetic data; first real run on partial weather was REJECTED by the gate (see DECISIONS)
- [x] Shock seasons handled (`reference/shocks.csv`, incl. 2021–22 Maha fertilizer ban). — shocks.csv applied: shocks excluded from training, flagged in API
- [ ] API + UI: yield range band, risk badge, reasons.
- **Accept**: models that pass the gate (`docs/05`) are live; crops that fail show historical ranges instead; evaluation report saved in `ml/reports/`.

---

## Phase 4 — Economics (weeks 14–17)

- [ ] Price seasonality (L3), farm-gate factors, Monte Carlo economics (L4), break-even, crowding indicator.
- [ ] Money tab in UI; prices screen with historical bands.
- [~] Events pipeline (collect → LLM extract → review) + "past events" in crop detail. — extract (keyword stub, review-gated) + store + approve + rain cross-check done; no LLM, no live news fetching, no admin UI
- **Accept**: economics available for every pilot crop × pilot DS division (or explicit "cost data not available"); ranges only; advisor review of 10 examples.

---

## Phase 5 — Farmer reports, Android app, automation (weeks 17–24)

- [~] Legal review of privacy policy, consent, DPIA (human + lawyer) — **before** collecting real data. — DRAFTS written in docs/legal + reference/consent_texts.json; NOT reviewed - human + lawyer required
- [ ] Phone OTP auth (💰 SMS — confirm budget), consents, farms, reports CRUD, offline queue, personal farm record, export/delete.
- [~] Nightly QA, reliability scores, aggregates (k ≥ 5), community prices. — outlier flags + k>=5 aggregates + community prices endpoint done and DB-tested; reliability score is a constant 0.5 (no update logic yet); no scheduler
- [ ] Admin console: pipeline status, event review, flagged reports, outlook entry, models.
- [~] Capacitor Android app, FCM alerts, local reminders; Play Store internal → closed testing (💰 developer account). — config scaffold only (mobile/); nothing built
- [ ] Seasonal refresh & retraining workflow with promotion gate and report (`docs/10`).
- **Accept**: a full seasonal refresh runs end-to-end in staging and produces the report; closed test with ≥ 20 farmers through Agrarian Service Centres; feedback collected.

---

## Phase 6 — Field test & scale (season 2+)

- [ ] Fix top usability issues from the field test.
- [ ] Add crops (vegetables, pulses, OFCs) and all 25 districts (mostly config + reference tables + advisor review).
- [ ] After ≥ 2 seasons of reports: farm-gate prices from community data; test farmer yields as extra labels (L5).
- [ ] Optional: WhatsApp/SMS channels, officer mode, satellite crop-condition (NDVI from Sentinel-2/MODIS) layer.
- [ ] Sustainability: partnerships (DOA, universities, NGOs), grant applications, hosting budget.

---

## Definition of done (every task)
- Code + tests + docs updated; CI green.
- Data provenance & estimation flags present.
- UI strings in all three languages.
- No new personal data stored without checking `docs/09`.
