# Decisions Log

Format: `YYYY-MM-DD — Decision — Reason`

- 2026-12-19 — Gridded datasets (CHIRPS, ERA5-Land / Open-Meteo) are the base weather layer; stations are used for validation & bias correction — Gridded data is complete since 1981; station records have gaps and restricted access.
- 2026-12-19 — News and documents are used only to build an events catalogue, never to create numeric weather or yield values — Text can't give reliable daily measurements; honesty of the dataset.
- 2026-12-19 — Fertilizer advice is a verified lookup of DOA recommendations, not a model — Official recommendations exist; a model would only be a worse, riskier copy.
- 2026-12-19 — No single "best crop"; ranges + crowding indicator — Avoid herding-driven price crashes.
- 2026-12-19 — Pilot: Paddy, Maize, Big onion, Green chilli, Beans × Anuradhapura, Matale, Badulla — Covers dry, intermediate and up-country conditions with good data availability.
- 2026-12-19 — PWA first, Android via Capacitor later — One codebase; fastest route to farmers.
- 2026-12-19 — Seasonal retraining ~1 Sept and ~1 March with promotion gate — Aligns with Maha/Yala; keeps everything ≤ 6 months old.
- 2026-12-19 — Farmer-derived figures published only with k ≥ 5 reporters — Privacy (PDPA) and robustness to fake reports.
- 2026-12-19 — Phase 0/1 scaffold built: monorepo layout, `uv` venv (Python 3.12), ruff + mypy strict, pytest — CLAUDE.md §4/§5 defaults.
- 2026-12-19 — Reference tables for fertilizer, crop calendar, suitability and requirements are **header-only** until a human digitises and verifies DOA data — CLAUDE.md rule 5; the API answers "Ask your Agriculture Instructor" / "not covered" instead of guessing.
- 2026-12-19 — District P-codes (LKxx) and approximate district-town coordinates for the 3 pilot districts were entered from general knowledge and flagged `pcode_verified=false` / `coord_note`; replace with HDX gazetteer + DS centroids in task 1.1 — needed a working forecast before the HDX load exists.
- 2026-12-19 — Pipeline run log written to `data/interim/ops/pipeline_runs.jsonl` (mirrors `ops.pipeline_runs`) — lets pipelines run before Postgres is up.
- 2026-12-19 — Processed outputs are CSV for now, Parquet once pyarrow is added with the first large load — keeps the dependency list small for the first slice.
- 2026-12-19 — Web UI kept deliberately plain (no Tailwind/charts yet): simple selects/cards, own tiny i18n provider; will be re-skinned from the template the owner will supply. next-intl/PWA/offline are deferred to Phase 2 proper.
- 2026-12-19 — L1 suitability, L3 seasonality, L4 Monte Carlo and baseline B0 implemented as pure, tested functions; they return "not covered"/refuse on missing inputs (e.g. missing CCPI months) instead of estimating.
- 2026-12-19 — Local dev ports: API 8000, web 3200 (3000 and 3100 were occupied by unrelated processes on this machine). CORS origins via `AGRI_CORS_ORIGINS`.
- 2026-12-19 — Data requests to Met Dept / NRMC / SEPC / DCS / HARTI and the Copernicus CDS key are **not sent/created** — they need the human (CLAUDE.md "ask before sending any message"). Dates to be logged here when sent.

- 2026-12-19 — **Supersedes the earlier "LKxx district P-codes" entry**: all codes are now the HDX/OCHA scheme (`LKA.001` province, `LKA.001.001` district, `LKA.001.001.001` DS division); the from-memory codes were wrong and were fully migrated (code, tests, aliases). 339 DS divisions loaded with representative points.
- 2026-12-19 — CBSL daily price reports are **not scraped**: cbsl.gov.lk returns 403 "Not Allowed" to automated clients, even for robots.txt. Per CLAUDE.md rule 19 we stopped and did not spoof a browser UA. Ingest is a manual drop-folder (`data/manual/cbsl_price_reports/`, `agri cbsl-inspect`) and **no parser exists** until a human supplies real sample PDFs (rule 22). Status in docs/01: manual download / request access.
- 2026-12-19 — DCS paddy parser rules: 14 numeric columns per district row; "-" and "_" are nil; footnote `*` stripped; Uda Walawe and Mahaweli H rows skipped and affected districts carry `coverage_note`; yield 0 on an empty scheme becomes null; nett harvested x yield must match production within 5%. Seasons before 2015-16 have garbled digit spacing and are deliberately left unparsed rather than guessed.
- 2026-12-19 — Rainfall onset = first wet day (>= 1 mm) of the first 5-day window with >= 25 mm that is not followed by a 10-day dry spell within 30 days; season features are NaN if > 5 % of days are missing.
- 2026-12-19 — Open-Meteo history requests are weighted heavily and rate-limited (HTTP 429): `fetch_raw` retries up to 3 times with >= 60 s back-off and history uses a 20 s gap; downloads resume (existing outputs skipped).
- 2026-12-19 — Yield model target is the anomaly vs a trend computed only from earlier same-type seasons; labels are DCS-reported yields only (never estimated); shock seasons excluded from training; promotion gate = beats B0 and B1 on MAE, p10-p90 coverage 0.70-0.90, within 2 % of the live model, validation ok, PSI < 0.25. First (partial-data, 7 test observations) run was REJECTED; nothing is registered or live.
- 2026-12-19 — Farmer reports: bushel weight and bag size are never assumed (client must supply); only paddy has a documented plausibility range (others flagged `yield_unchecked`); price band check is `price_unchecked` until a market reference exists; aggregates count distinct users (one vote each), exclude flagged rows, and are rebuilt nightly so rows that fall below k=5 (e.g. after consent withdrawal) disappear.
- 2026-12-19 — Events: keyword extractor only (English, exact district names, confidence capped at 0.7); everything stored `pending`; only a reviewer can approve. LLM extraction not wired (costs money).
- 2026-12-19 — Consent, privacy policy and DPIA are drafts in `docs/legal/` + `reference/consent_texts.json`, explicitly marked unreviewed; si/ta wording needs native-speaker review.
- 2026-12-19 — Process note: an over-broad `pkill` earlier probably stopped two unrelated local dev servers (ports 3000, 3100); the user was told. Only PID-specific stops are used from now on.
