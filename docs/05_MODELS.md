# 05 — Models and Analytics

> Four layers, from simplest to most complex. Each layer must work and be useful on its own before the next is added. The yield model is a **risk adjuster** on top of official rules, never a replacement for them.

| Layer | What | Phase |
|---|---|---|
| L1 Suitability rules | Which crops suit this AEZ + season (DOA rules) | 2 |
| L2 Yield / risk model | Expected yield range & risk for this season under weather scenarios | 3 |
| L3 Price seasonality | Typical price by month, p10–p90 | 4 |
| L4 Economics | Profit range & break-even = L2 × L3 − cost | 4 |
| L5 Farmer-data enhanced | L2–L4 improved with farmer reports | 5+ |

---

## L1 — Suitability rules (deterministic)

Inputs: location's `aez_dominant`, `elevation`, current/next `season_type`, today's date, `agri.crop_suitability`, `agri.crop_calendar`, `agri.crop_requirements`, `wx.seasonal_outlooks`.

Logic per crop:
1. Base class from `crop_suitability` (recommended / possible / not_recommended). Missing → "not covered".
2. Requirement check (from `crop_requirements`): local long-term seasonal mean temperature and rainfall (1991–2020, from `wx.season_features`) inside optimal range → keep; inside absolute but outside optimal → downgrade one level with reason; outside absolute → not_recommended.
3. Timing: if today is past the sowing window for this season, show "sowing window closed — next window: …".
4. Seasonal outlook adjustment (text only in L1): if outlook p_below ≥ 0.45 and crop drought_tolerance = low → add caution "below-normal rain expected".
5. Output: `{crop, class, reasons[], sowing_window, duration_days, source_refs[]}`.

Reasons are **codes** (e.g. `RAIN_BELOW_OPT`, `SOW_WINDOW_CLOSED`, `AEZ_RECOMMENDED`) translated in the UI.

---

## L2 — Yield / risk model

### Target
- Per crop, **district × season × irrigation_type** yield from `agri.crop_stats` (real values only; `is_estimated = false`).
- Use **yield anomaly** relative to a district-specific trend (technology/variety improvements):
  `anomaly = (yield − trend) / trend`, trend = LOESS or linear over a rolling 15-season window, fitted **only on past seasons** (no look-ahead).
- Paddy: separate models or a categorical feature for irrigation type (major irrigation is far less weather-sensitive than rainfed).

### Features (district level = cropland-weighted average of DS-division features)
- Weather (season-aligned windows from `wx.season_features`): total rain, early-season rain (first 30/60 days), onset date, longest dry spell, heavy-rain days, heat days, Tmax/Tmin means, ET0, water balance, anomalies.
- Climate indices: ONI (mean over season), IOD.
- Previous-season anomaly (persistence), irrigation share (from DCS major/minor/rainfed extents).
- Event flags (approved events: flood/drought/pest in district-season) — test with and without.
- Policy shocks: add a manual flag for **2021–22 Maha** (chemical fertilizer import ban → nationwide yield collapse, not weather-driven) and other known shocks; record them in `reference/shocks.csv` with sources. Exclude or flag these seasons — test both.

### Models
1. **Baseline B0**: anomaly = 0 (i.e. yield = trend).
2. **Baseline B1**: ridge regression on 4–6 core weather features.
3. **Candidate**: LightGBM with monotonic constraints where physically sensible (e.g. more dry-spell days → not higher yield for rainfed), quantile objective for p10/p50/p90 (or conformal prediction intervals around p50).
Keep the model small; data is ~25 districts × ~2 seasons × ~40 years for paddy (fewer for other crops).

### Validation (no random splits)
- **Rolling-origin by season**: train on seasons < S, predict S, for S over the last 10–15 seasons.
- Also leave-one-district-out to test spatial generalisation.
- Metrics: MAE of yield (kg/ha), MAPE, skill vs B0 and B1, interval coverage (p10–p90 should contain ~80 % of outcomes), and **direction accuracy** for bad seasons (anomaly < −15 %).
- A crop's model goes live only if it beats B0 **and** B1 on rolling-origin MAE and coverage is 70–90 %. Otherwise the app shows L1 + "typical yield range in your district" (historical p10–p90) instead of a model prediction.

### Local (DS-division) predictions
The model is trained on district data but applied with **the DS division's own weather features**, producing a local risk estimate. UI text: "Estimated for your area from local weather; based on district records." Record this limitation in the UI's ⓘ panel.

### Weather scenarios for the coming season
At prediction time the season's weather is unknown:
1. Build three scenarios per DS division from history: **dry / normal / wet** = seasons in the lower / middle / upper tercile of local seasonal rainfall (1991–2020); scenario features = median features of those seasons.
2. Weights: from the latest seasonal outlook (p_below, p_normal, p_above) for the region; if none, use ENSO-conditional historical frequencies; if none, 1/3 each.
3. Predict p10/p50/p90 under each scenario; also a **weighted** mixture (sample-based).
4. As the season progresses, replace scenario features with **observed-so-far + scenario remainder** (update weekly).

### Risk level
From weighted p50 anomaly & p10: `high` if P(anomaly < −20 %) ≥ 0.3; `medium` if ≥ 0.15; else `low`. Thresholds in config.

### Explanations
- SHAP values per prediction → top 3 features → reason codes with direction (e.g. `EARLY_RAIN_LOW ↓`, `ENSO_LA_NINA ↑`). UI turns codes into short sentences in si/ta/en.

---

## L3 — Price seasonality (descriptive, not forecasting)

- From `econ.prices_daily` (real values only), per commodity × market × price type:
  - Deflate to current rupees with CCPI.
  - Monthly median, p10, p90 across years (last 10 years, min 5 years with data).
  - STL decomposition (statsmodels) for a seasonal index chart.
- UI: "In the last 10 years, beans at Dambulla were usually cheapest in X and most expensive in Y (in today's rupees)". Current price shown against the historical band.
- **No point forecasts** in the first version. A forecasting model may be added later only if a rolling backtest beats the "same month last year, inflation-adjusted" baseline by ≥ 15 % MAPE — record the decision.

---

## L4 — Economics

For each DS division × crop × upcoming season:
1. **Cost** (Rs/acre): `econ.cost_of_cultivation` for district (or neighbour-zone), adjusted to current prices (see `docs/02` §E2).
2. **Yield distribution**: L2 weighted mixture if live, else district historical p10–p90 (trend-adjusted).
3. **Price distribution at harvest month**: harvest month = sowing window + duration. Use L3 band for that month at the nearest relevant market, converted to **farm-gate** with `econ.farmgate_factors` (flag as estimate). Later: farmer-report medians (k ≥ 5).
4. **Monte Carlo** (10k draws, independent yield & price, optionally negative correlation if supported by data): revenue, profit → p10/p50/p90.
5. **Break-even yield** = cost / expected farm-gate price (p50). Also break-even price = cost / expected yield (p50).
6. **Crowding indicator**: planned extent this season (`agri.crop_plans`) vs 5-year average actual extent → "more land than usual is planned for this crop" when ratio > 1.15.
7. Output to `ml.economics` with `price_basis` (market, months, factor, data years) for transparency.

UI shows ranges only, never a single profit number, plus the crowding indicator.

---

## L5 — Farmer-data enhancement (after ≥ 2 seasons of reports)

- Farm-gate price: replace/blend `farmgate_factors` with district medians from `app.report_aggregates` (k ≥ 5).
- Yield labels: add farm-level reported yields (quality-weighted, robust to outliers) as an additional training set at **AEZ × season** level; validate that adding them improves rolling-origin MAE on **official** district yields before using.
- Planting dates: observed sowing distributions refine crop calendars locally.

---

## Model registry & promotion

- Each training run writes `ml.models` (status `candidate`) with metrics and baseline metrics, and saves artifacts (`ml/artifacts/<model_id>/` or MLflow).
- Promotion gate (automated in `docs/10`): candidate replaces live only if rolling-origin MAE ≤ live MAE × 1.02 **and** beats both baselines **and** coverage within 70–90 % **and** no validation check failed. Otherwise status `rejected` and an alert.
- Previous live model → `retired` but kept for rollback.

## Folder layout

```
ml/
├── features/        # build_season_features.py, scenarios.py
├── yield_risk/      # train.py, evaluate.py, predict.py, explain.py
├── prices/          # seasonality.py
├── economics/       # simulate.py
├── rules/           # suitability.py
├── registry.py
└── precompute.py    # writes ml.predictions, ml.economics, ml.location_summary for every DS division
```
