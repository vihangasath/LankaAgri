# 02 — Data Gaps, Completion and Data Creation

> Official Sri Lankan data is incomplete: station records have gaps, some crops lack district yields, cost tables are years old, the AEZ map may only exist as an image, and some prices are missing on holidays. This document says **exactly how each gap is filled or each derived dataset is created**, and the rules that keep the result honest.

## 0. Ground rules (apply to everything below)

1. **Prefer a complete real source over an estimate.** E.g. gridded rainfall (complete) beats an interpolated station series.
2. **Every estimated value is flagged**: `is_estimated = true`, `estimation_method = '<method_id>'` (one of the IDs below), `estimation_inputs` (JSON: which sources/rows were used).
3. **Estimated values are never used as training labels.** They may be shown in the UI with an "estimated" badge.
4. **Every method is validated** by hiding known values and measuring error (hold-out test). Record the error in `docs/DECISIONS.md` and in the `estimation_methods` table. If error is too large (thresholds below), don't publish the estimate.
5. **News and documents give events, not numbers.** We never turn a news sentence into a rainfall amount or a yield figure. We use news to build an events catalogue and to sanity-check data.
6. Synthetic data only in `fixtures/` for tests/UI.

## Method IDs (store these exact strings)

| method_id | Used for | Short description |
|---|---|---|
| `grid_direct` | Weather | Value taken directly from a gridded dataset (not an estimate in the usual sense; `is_estimated=false` but `source=chirps/era5land`) |
| `grid_bias_corrected` | Weather | Gridded value corrected with station data via quantile mapping |
| `station_gap_grid_fill` | Weather | Missing station day filled from bias-corrected grid cell |
| `ffill_price_short` | Prices | Forward-fill across ≤ 3 missing working days |
| `interp_price_linear` | Prices | Linear interpolation across 4–10 missing working days |
| `market_ratio` | Prices | Missing market derived from another market × rolling median ratio |
| `farmgate_discount` | Prices | Farm-gate = market wholesale × discount factor (from HARTI studies / farmer reports) |
| `ccpi_inflate` | Costs | Old cost scaled by CCPI (or input-specific index) to current month |
| `component_update` | Costs | Cost recomputed with current input prices (fertilizer, labour wage) and old quantities |
| `neighbour_zone` | Costs, calendars | Value borrowed from nearest district in the same AEZ group |
| `yield_impute_model` | Yields | District-season yield estimated by a regression on weather + neighbours (display only, never a label) |
| `admin_disaggregate` | Yields/area | District value spread to DS divisions using cropland area weights |
| `digitised_manual` | Maps/tables | Hand-digitised from an official image/PDF, double-checked |
| `ecocrop_fallback` | Crop requirements | Crop climate tolerance taken from FAO ECOCROP when DOA guidance is absent |
| `llm_extracted_reviewed` | Events | Event extracted from a news/report text by an LLM and approved by a human reviewer |

---

## A. Weather

### A1. The base layer is already complete
- Rainfall: **CHIRPS** daily, 1981 → present, ~5 km. No gaps.
- Temperature, humidity, radiation, wind, ET0: **ERA5-Land** (or Open-Meteo archive, which is ERA5-based), 1950 → present. No gaps.
- So for every DS division and every day since 1981 we have a full weather record **without any gap-filling**.

Build: for each DS division, compute area-weighted mean of all grid cells overlapping its polygon (use `rioxarray` + `exactextract` or `xarray` masks). Also store the value at the DS division **centroid** cell. Store daily in `weather_daily` with `source` and `method='grid_direct'`.

### A2. Bias correction with stations (`grid_bias_corrected`)
Gridded rainfall can under/over-estimate locally (especially in the hills).
1. When Met Dept station data arrives, pair each station with its grid cell.
2. Fit **empirical quantile mapping** per station per month (use `xclim.sdba` or `python-cmethods`) on 1981–2015; test on 2016 → present.
3. Accept if corrected series improves monthly-total MAE and keeps wet-day frequency within ±10 %.
4. Spread the correction to DS divisions by inverse-distance weighting of station correction factors within the same climatic zone (max 30 km), else leave uncorrected.
5. Keep both raw and corrected values; the app uses corrected where available.

### A3. Station gaps (`station_gap_grid_fill`)
Only needed if we display station series. Fill missing days from the bias-corrected grid cell; flag each filled day. If > 30 % of a year is missing, don't display that station-year.

### A4. Cross-checking with events (the "what actually happened" check)
For each event in the events table (floods, droughts — §F), check that gridded rainfall agrees (e.g. a flood event should coincide with a high multi-day rain total in that DS division; a declared drought with a negative rainfall anomaly). Disagreements go into a review list — they reveal grid errors or wrong event locations. **We don't overwrite weather numbers based on news**; we investigate and, if the grid is clearly wrong, prefer station data for that area/period.

### A5. Derived weather features (computed, not estimated)
Per DS division × season: total rain, rain in first 30/60 days, rainy-season onset date (first 5-day window with ≥ 25 mm followed by no 10-day dry spell — document thresholds), longest dry spell, count of heavy-rain days (≥ 50 mm), heat days (Tmax ≥ 35 °C), mean Tmin/Tmax, cumulative ET0, water balance (rain − ET0), anomaly vs 1991–2020 baseline (z-score / percent of normal).

---

## B. Geography

### B1. Location table
Built from HDX boundaries (admin 1–4 with P-codes). Each DS division gets: district, province, centroid, area, elevation (DEM), dominant AEZ (largest overlap) + list of AEZs with overlap %, list of grid cells with weights, SoilGrids summary (pH, SOC, texture), climatic zone (wet/intermediate/dry).

### B2. AEZ map if only an image/PDF exists (`digitised_manual`)
1. Request the shapefile from DOA NRMC first.
2. If not available: georeference the official map image in QGIS (≥ 10 ground control points: district corners, coastline features), RMS error < 1 km.
3. Trace AEZ polygons; snap to coastline from HDX admin 0.
4. Second person checks labels against the original.
5. Store with `estimation_method='digitised_manual'`, note scale limitations in the UI ("zone boundaries are approximate").
6. For DS divisions crossing zones, use the dominant zone but show "Your area is on the boundary of X and Y".

### B3. Name aliases
Create `reference/admin_aliases.csv`: every spelling seen in any source (English variants, abbreviations like "A'pura", "N'Eliya", Sinhala & Tamil names) → P-code. Every parser must map names through this table; unmapped names fail validation.

---

## C. Crop statistics (yields, extents)

### C1. What's available
- Paddy: complete district × season series (DCS), split by irrigation type. Excellent.
- Other field crops & vegetables: DCS/FEWS NET/AgStat — coverage varies (some crops national-only, some seasons missing).

### C2. Harmonise first
- Standard season IDs (`2024-25-MAHA`, `2025-YALA`).
- Units → ha, kg/ha, metric tonnes. Paddy sometimes reported per acre or in bushels (1 bushel paddy ≈ 20.9 kg — verify DCS convention and store the factor used).
- District changes: Kilinochchi created 1984; Mullaitivu/Vavuniya changes; Ampara East/West and Sabaragamuwa "major areas" reported separately in some tables — map them to districts with a documented rule.

### C3. Missing district-season values (`yield_impute_model`, display only)
- Fit a model: yield anomaly ~ seasonal weather features + same-season anomaly of neighbouring districts + trend.
- Validate with leave-one-district-season-out; publish imputed values only if MAPE < 15 %. Otherwise show "no data".
- **Never use imputed yields as labels.**

### C4. Local (DS-level) estimates (`admin_disaggregate`)
We do **not** have DS-level yields. For display, district yield is shown as "district average". The model's local risk score comes from local weather features fed into a district-trained model (see `docs/05`). Extents can be disaggregated with cropland-area weights (e.g. ESA WorldCover cropland or paddy-land layers) — flag as estimated.

### C5. Farmer reports (later)
After ≥ 2 seasons and k ≥ 5 reporters per crop × AEZ, farmer-reported yields become an additional **label source** (with quality weights) — see `docs/09`.

---

## D. Crop calendars, suitability and requirements

Create (manually, version-controlled):
- `reference/crop_calendar.csv`: crop, variety_group, aez_group, season, sowing_window_start, sowing_window_end, duration_days, harvest_window, water_need_class, source_url, page, publication_year.
- `reference/crop_suitability.csv`: crop × AEZ → suitability class (`recommended` / `possible` / `not_recommended`) per season, with source.
- `reference/crop_requirements.csv`: crop → optimal & absolute temperature and seasonal rainfall ranges, elevation range, sensitivity notes (waterlogging, drought), source.

Order of sources: DOA publications (crop RDI pages, variety leaflets) → AgStat / DOA extension leaflets → FAO ECOCROP (`ecocrop_fallback`) → if nothing: leave empty and mark "not covered".
For gaps for a specific zone where DOA has a neighbouring-zone recommendation: copy with `neighbour_zone`, flag, and ask the agronomist advisor to confirm before publishing.

---

## E. Economics

### E1. Prices
- Parse every CBSL daily report (2010 → present minimum) into `prices_daily` (market, commodity, wholesale/retail, Rs/kg, date).
- **Missing days** (weekends/holidays are not gaps — the market calendar is working days only): ≤ 3 working days → `ffill_price_short`; 4–10 → `interp_price_linear`; > 10 → leave missing.
- **Missing market** for a commodity: `market_ratio` using 90-day rolling median ratio to a market that has the price, only if the ratio's coefficient of variation < 0.25.
- **Farm-gate estimate** (`farmgate_discount`): discount factor per commodity from HARTI producer-price data / studies; later replaced by farmer-report medians per district (k ≥ 5). Always labelled "estimated farm-gate price".
- Seasonal price patterns: monthly median and p10–p90 per commodity × market, computed on real (non-estimated) prices only, deflated to current rupees with CCPI.

### E2. Cost of cultivation
- Digitise DOA Cost of Cultivation tables for pilot crops × districts × latest available seasons.
- Bring to current prices:
  1. Preferred `component_update`: keep input **quantities** (labour days, kg fertilizer, kg seed, machinery hours), apply **current** input prices (fertilizer bag prices, current daily wage, seed price).
  2. Otherwise `ccpi_inflate`: scale by CCPI ratio (target month / survey month).
- Missing district: `neighbour_zone` (same AEZ group). Missing crop entirely: show "cost data not available" (do not invent).
- Store both original and adjusted values; show "based on DOA survey YYYY, adjusted to prices of MMM YYYY".

### E3. Planned extents
Parse the Ministry's Crop Production Programme PDF each year into `crop_plans` (season × district × crop × target extent & production). No estimation.

---

## F. Events catalogue from news, reports and documents

This is where the "scrape the news / go through documents" idea is used — **correctly**.

### F1. Pipeline
1. **Collect**: DMC situation reports, ReliefWeb API, DesInventar (historical), CBSL price-report reason lines, news RSS/search for keywords per language:
   - EN: flood, drought, cyclone, landslide, crop damage, paddy damage, fall armyworm, pest, price hike, shortage
   - SI/TA equivalents (have native speakers provide the keyword list).
2. **Extract**: send article text to an LLM with a strict JSON schema:
   ```json
   {"event_type": "flood|drought|cyclone|landslide|pest|disease|market_disruption|other",
    "start_date": "YYYY-MM-DD", "end_date": "YYYY-MM-DD|null",
    "locations": [{"name": "...", "level": "district|ds|gn|town"}],
    "crops_affected": ["paddy", ...], "severity": "low|medium|high|unknown",
    "quantities": [{"what": "hectares damaged", "value": 1200, "unit": "ha"}],
    "quote": "<=25 words supporting the extraction",
    "confidence": 0-1}
   ```
3. **Geocode** location names via `admin_aliases` → P-codes; unresolved → review queue.
4. **Deduplicate**: same type + overlapping dates + overlapping locations → merge, keep all source URLs.
5. **Review**: a human approves events in the admin console before they go live (`llm_extracted_reviewed`). Official sources (DMC, DesInventar) can be auto-approved.
6. **Store** in `events` with every source URL.

### F2. Uses
- UI: "Past events in your area" and context for alerts.
- Model: event flags as features/explanations of anomalous seasons; also to exclude or down-weight seasons with disasters if they distort training (test both).
- Data QA: cross-check with weather (§A4) and prices (price spikes should follow supply shocks).

### F3. What we do NOT do with news
- No converting text into rainfall/temperature values.
- No yield numbers from news unless the article quotes an official figure — then store as an event quantity with the quote and URL, never in `crop_stats`.

---

## G. Fertilizer

- Only from DOA publications, digitised by hand into `reference/fertilizer_recommendations.csv`, **checked by a second person**, then `verified_by` set.
- Missing crop/zone combination → app says "Ask your Agriculture Instructor". **No estimation method exists for fertilizer by design.**

---

## H. Farmer-reported data quality (summary — details in `docs/09`)

Range checks, unit normalisation, outlier detection (robust z-score per crop × district × season), reporter reliability score, comparison with official prices/yields, k ≥ 5 aggregation threshold, median rather than mean.

---

## I. Acceptance thresholds (defaults; record changes in DECISIONS.md)

| Estimate | Publish only if |
|---|---|
| Bias-corrected rainfall | Monthly MAE improves vs raw grid on test years |
| Interpolated prices | Hold-out MAPE < 10 % |
| Market-ratio prices | Hold-out MAPE < 15 % |
| Imputed yields | Hold-out MAPE < 15 % (display only) |
| Inflated costs | Spot-checked against any newer survey/news figure within ±20 % |
| Digitised AEZ | Second-person label check 100 %, georef RMS < 1 km |
