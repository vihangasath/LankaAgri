# 03 — Data Pipeline

> How raw sources become clean, validated, joined tables in Postgres. Read `docs/01` (sources) and `docs/02` (gap rules) first.

## 1. Stages

```
download → raw (immutable) → parse → interim → clean/standardise → gap-fill (flagged) → validate → processed → load (Postgres) → precompute (per DS division)
```

| Stage | Location | Rule |
|---|---|---|
| download | `data/raw/<source_id>/<YYYY-MM-DD>/` | Never overwrite. Save original filename + `manifest.json` (url, sha256, retrieved_at, http status). |
| parse | `data/interim/<source_id>/` (Parquet) | One parser per source & layout version. Keep raw column names + `source_file`, `source_page`. |
| clean | `data/interim/<source_id>/clean/` | Map names via `reference/admin_aliases.csv` and `reference/crop_aliases.csv`; convert units; standard season IDs; dates as ISO. |
| gap-fill | `data/interim/<source_id>/filled/` | Only documented methods from `docs/02`; add `is_estimated`, `estimation_method`, `estimation_inputs`. |
| validate | — | pandera schema per table (types, ranges, uniqueness, foreign keys, allowed values). Fail = stop + alert. |
| processed | `data/processed/<table>/` (Parquet) | Versioned by run ID. |
| load | Postgres | Upsert by natural key; record `pipeline_runs` row. |
| precompute | Postgres `location_*` tables | See `docs/06` §3. |

## 2. CLI

`pipelines/cli.py` (Typer):

```
agri sources list                 # show sources + last successful run
agri run <source_id> [--from DATE] [--to DATE] [--dry-run]
agri run-all --cadence daily|monthly|seasonal
agri build locations              # location table from HDX + AEZ + grids + soils + DEM
agri build features --season 2025-26-MAHA
agri validate <table>
agri load <table>
agri precompute --season <id>
```

Every command writes a `pipeline_runs` row: `run_id, source_id, started_at, finished_at, status, rows_in, rows_out, rows_estimated, checks_failed, message`.

## 3. Per-source implementation notes

### Weather
- **`openmeteo_archive`** (start here — fastest): for each DS division centroid (and later grid cells), request daily `precipitation_sum, temperature_2m_max, temperature_2m_min, relative_humidity_2m_mean, et0_fao_evapotranspiration, shortwave_radiation_sum, wind_speed_10m_max` from 1981-01-01. Batch multiple coordinates per request where the API allows; respect rate limits; cache per coordinate-year.
- **`chirps`**: download daily global or Africa/Asia subset NetCDF per year, clip to Sri Lanka bbox (lon 79.4–82.0, lat 5.8–10.0), compute DS-division area-weighted means. Store clipped cube as Parquet/Zarr in `data/processed/chirps/`.
- **`era5land`**: `cdsapi` monthly requests for SL bbox, hourly → daily aggregation (sum precip, max/min temp, mean RH from temp + dewpoint, sum radiation). Same zonal-stats step.
- **`openmeteo_forecast`**: not stored historically in bulk — fetched by the API with a 1-hour cache per DS division; optionally keep daily snapshots for forecast-skill evaluation.
- **`metdept_stations`**: parser depends on the format received; load to `weather_station_daily`.
- **`enso_oni`**, `iod_dmi`: small text tables → `climate_indices`.
- **Seasonal outlook**: manual entry form in admin console (`seasonal_outlooks`: season, zone/region, below/normal/above probabilities, source URL, issued date).

### Geography
- `agri build locations`: HDX admin3 (DS) & admin4 (GN) polygons → `locations`; overlay AEZ polygons → dominant AEZ + overlaps; DEM zonal mean/min/max; SoilGrids zonal means (0–30 cm pH, SOC, clay, sand); grid-cell weights for CHIRPS and ERA5-Land; climatic zone.
- Output check: every DS division has district, AEZ, ≥ 1 grid cell; counts match HDX gazetteer.

### Crops
- **`dcs_paddy`**: scrape season pages (HTML tables; older seasons PDF via pdfplumber). Columns: district, irrigation_type (major/minor/rainfed/all), sown_ha, harvested_ha, avg_yield_kg_ha, production_mt. Convert acres/bushels if needed (document factors).
- **`dcs_seasonal_crops`**: HTML tables, wide by season → long format.
- **`agrimin_cpp`**: camelot (lattice) on the yearly PDF; manually verify totals against PDF summary rows.
- **Validation**: yield within crop-specific plausible range (e.g. paddy 1,000–7,500 kg/ha); harvested ≤ sown; production ≈ harvested × yield (±5 %).

### Fertilizer, calendars, suitability
- Manual CSVs in `reference/`, loaded with strict validation. Each row: `source_url`, `source_page`, `publication_year`, `entered_by`, `verified_by`, `verified_at`.

### Prices
- **`cbsl_daily_prices`**: enumerate working days, build URL with both filename patterns, download, detect layout era (by header text), parse tables with pdfplumber, extract the summary "reason" bullets into `price_notes`. Commodity names → `reference/commodity_aliases.csv`.
- Validation: price > 0; wholesale ≤ retail × 1.2 (flag, don't drop); day-over-day change > 60 % → flag for review.
- **`harti_prices`**: once format confirmed.

### Economics
- **`doa_coc`**: camelot/pdfplumber per volume; manual verification of every table for pilot crops (these are few and important). Store original values + `price_reference_month`.
- **`dcs_ccpi`**: monthly index → `price_indices`.

### Events
- `pipelines/events/`: collectors (DMC, ReliefWeb, DesInventar, RSS), LLM extractor (JSON schema in `docs/02` §F), geocoder, deduplicator, review queue. LLM calls must be cached by article hash.

## 4. Validation library

- pandera `DataFrameModel` per table in `pipelines/validate/schemas.py`.
- Cross-table checks in `pipelines/validate/cross.py`: every `location_id`/`district_id`/`crop_id` exists; season IDs valid; no duplicate natural keys.
- Data freshness checks: each source has `max_staleness` (e.g. prices 3 working days, CHIRPS 45 days, forecast 3 hours). Breach → alert + "data delayed" badge in UI.

## 5. Provenance

`data_sources` table describes each source (from `docs/01`). Every fact table has `source_id`, `source_url`, `retrieved_at`, `run_id`, `is_estimated`, `estimation_method`. The UI's "ⓘ Source" button reads these.

## 6. Testing

- `tests/sources/fixtures/` holds a small real sample file per source & layout (e.g. one CBSL PDF per year-era, one DCS HTML page). Parser tests assert exact parsed values.
- Gap-fill methods have hold-out tests that compute error and assert thresholds from `docs/02` §I.
- CI runs all tests + `ruff` + `mypy` on every push.

## 7. Performance notes

- ~330 DS divisions × ~16,000 days (1981→2026) × ~8 variables ≈ 42 M values → fine in Postgres if partitioned by year, or keep daily history in Parquet and load only seasonal aggregates + last 2 years daily to Postgres. **Default: daily history in Parquet (DuckDB for queries), seasonal features + recent daily in Postgres.**
