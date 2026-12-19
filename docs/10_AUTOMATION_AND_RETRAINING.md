# 10 — Automation, Monitoring and Seasonal Retraining

> Goal: data refreshes itself (daily for fast data), and **everything — slow datasets and models — is refreshed at least every ~6 months**, aligned with the two seasons. Human effort: a few hours per season to fix broken parsers and approve the retrain report.

## 1. Schedules (Asia/Colombo time; cron in UTC = SL − 5:30)

| Job | Cadence | Sources / action |
|---|---|---|
| `forecast_refresh` | Hourly (or on-demand with 1 h cache) | Open-Meteo forecast for each DS division; derive weather hints & alerts |
| `alerts_ingest` | Every 30 min | Met Dept warnings page, DMC; create `wx.alerts`; push to FCM topics if severe |
| `weather_daily` | Daily 03:00 | Open-Meteo archive / ERA5-Land (latest days); recompute season-progress |
| `prices_daily` | Working days 20:00 | CBSL daily price report (+ HARTI when available); parse, validate, gap-fill |
| `farmer_reports_qa` | Daily 01:00 | Outlier flags, reliability scores, `app.report_aggregates` |
| `events_collect` | Daily 06:00 | ReliefWeb, DMC, news RSS → LLM extraction → review queue |
| `precompute_light` | Daily 04:00 | Refresh `ml.location_summary` (forecast-independent parts), price snapshots, economics with latest prices |
| `chirps_monthly` | Monthly, 25th | CHIRPS final for previous month; recompute features |
| `indices_monthly` | Monthly, 15th | ONI, IOD, CCPI, fertilizer/input prices (manual entry reminder) |
| `source_watch` | Monthly, 1st | Check DCS, data.gov.lk, Agrimin, DOA SEPC pages for new releases (hash the listing page; alert on change) |
| `seasonal_refresh` | **Twice a year: ~1 September (before Maha) and ~1 March (before Yala)** | Full refresh of slow datasets + **model retraining** (below) |
| `backup` | Daily | Postgres dump + Parquet snapshots to object storage; monthly restore test |

Tooling: GitHub Actions scheduled workflows (`infra/workflows/*.yml`) calling `agri run-all --cadence …`; move to Prefect when the number of jobs/dependencies grows. Each job has a timeout, retries (3, exponential backoff), and writes `ops.pipeline_runs`.

## 2. Seasonal refresh & retraining pipeline

Triggered automatically ~1 Sept and ~1 March (and manually from admin):

1. **Refresh slow data**: DCS crop stats (any new seasons), Agrimin crop production programme (new year's targets), DOA cost of cultivation (new volumes), crop calendars/suitability/fertilizer **review reminder** (human checks DOA pages for updated recommendations), AEZ (rarely).
2. **Validate** all tables; stop on failure.
3. **Rebuild features** (`wx.season_features`) for all past seasons + the season just finished.
4. **Retrain** each crop's yield/risk model (rolling-origin evaluation, `docs/05`).
5. **Promotion gate** (per crop):
   - candidate MAE ≤ live MAE × 1.02, **and**
   - beats baselines B0 and B1, **and**
   - p10–p90 coverage within 70–90 %, **and**
   - no data validation failures, feature drift within limits (PSI < 0.25 on key features).
   → pass: candidate becomes `live`, previous `retired`. Fail: keep live model, mark candidate `rejected`, alert.
6. **Recompute price seasonality** (adds the latest 6 months).
7. **Recompute scenarios** for the coming season using the latest seasonal outlook.
8. **Precompute** predictions, economics and summaries for every DS division for the coming season.
9. **Report**: auto-generated Markdown/HTML report to admins: data added, rows estimated, model metrics vs previous, promotions/rejections, top changes in advice by district. A human reads and acknowledges it in the admin console before the "new season" banner goes live.
10. **Rollback**: one click in admin (or CLI `agri models rollback <crop>`) restores the previous live model and recomputes.

Note: DCS final yields lag; each retrain uses the newest **published** labels (often one season behind). That's expected — weather, prices and outlooks keep the advice current between retrains.

## 3. Monitoring & alerts

| What | Check | Alert to |
|---|---|---|
| Job failures | `ops.pipeline_runs.status = failed` | Email/Slack/Telegram to maintainers |
| Freshness | source age > `max_staleness` | Alert + "data delayed" badge in UI |
| Parser breakage | row count drop > 50 % vs 30-day median, or schema change detected | Alert; keep last good data |
| Data drift | PSI on key weather/price features; share of estimated values > threshold | Weekly digest |
| API health | uptime checks on `/healthz`; p95 latency | Pager/email |
| Forecast skill (optional) | store daily forecast snapshots; compare to observed later | Monthly report |
| Farmer data anomalies | spikes in flagged reports, sudden community price moves | Admin queue |

## 4. Versioning
- Raw data immutable by date; processed tables versioned by `run_id`.
- Models versioned in `ml.models` with artifacts; code version (git SHA) stored with each model.
- `docs/DECISIONS.md` updated for threshold changes.

## 5. Human maintenance checklist (each season, ~2–4 hours)
- [ ] Read the seasonal refresh report; acknowledge.
- [ ] Fix any broken parser (government site layout changes).
- [ ] Check DOA pages for updated fertilizer / variety recommendations; update & re-verify CSVs.
- [ ] Enter Met Dept seasonal outlook.
- [ ] Enter current fertilizer and labour prices.
- [ ] Review pending events and flagged farmer reports.
- [ ] Spot-check advice for 3 random DS divisions per pilot district with the agronomist advisor.
