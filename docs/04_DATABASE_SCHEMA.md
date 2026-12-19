# 04 — Database Schema (PostgreSQL 16 + PostGIS)

> Schemas: `ref` (reference/lookup), `geo`, `wx` (weather), `agri` (crops, fertilizer), `econ` (prices, costs), `evt` (events), `ml` (models & predictions), `app` (users & farmer reports — privacy-sensitive), `ops` (pipeline runs). Migrations with Alembic. All timestamps `timestamptz` (UTC); dates as `date`. Internal units SI.

## Common provenance columns (on every fact table)

```sql
source_id          text NOT NULL REFERENCES ops.data_sources(source_id),
source_url         text,
retrieved_at       timestamptz,
run_id             uuid REFERENCES ops.pipeline_runs(run_id),
is_estimated       boolean NOT NULL DEFAULT false,
estimation_method  text REFERENCES ops.estimation_methods(method_id),
estimation_inputs  jsonb
```
(Shown below as `…provenance`.)

## ops

```sql
ops.data_sources(source_id PK, name, publisher, url, licence, access_type, update_cadence, max_staleness interval, notes)
ops.estimation_methods(method_id PK, description, validation_metric, validation_value, validated_at)
ops.pipeline_runs(run_id PK, source_id, cadence, started_at, finished_at, status, rows_in, rows_out, rows_estimated, checks_failed jsonb, message)
```

## ref / geo

```sql
geo.provinces(province_id PK /*P-code*/, name_en, name_si, name_ta, geom geometry(MultiPolygon,4326))
geo.districts(district_id PK, province_id FK, name_en, name_si, name_ta, geom)
geo.locations(                       -- DS divisions: the unit farmers choose
  location_id PK /*DS P-code*/, district_id FK, name_en, name_si, name_ta,
  centroid geometry(Point,4326), geom geometry(MultiPolygon,4326), area_km2,
  elevation_mean_m, elevation_min_m, elevation_max_m,
  climatic_zone text CHECK (climatic_zone IN ('wet','intermediate','dry')),
  aez_dominant text FK -> geo.aez, aez_overlaps jsonb, -- [{aez:"DL1b", pct:72}, ...]
  soil_ph_0_30, soil_soc_0_30, soil_clay_pct, soil_sand_pct,
  is_pilot boolean DEFAULT false)
geo.gn_divisions(gn_id PK, location_id FK, name_en, name_si, name_ta, centroid, geom)
geo.aez(aez_code PK, zone_group /*WL,WM,WU,IL,IM,IU,DL*/, description, rainfall_expectancy_mm, geom, …provenance)
geo.grid_cells(grid_id PK, dataset /*chirps|era5land*/, lon, lat, geom)
geo.location_grid_weights(location_id, grid_id, weight, PRIMARY KEY(location_id, grid_id))
ref.admin_aliases(alias PK, level, target_id)
ref.crops(crop_id PK, name_en, name_si, name_ta, category /*cereal|vegetable|ofc|fruit*/, cbsl_commodity_id, is_pilot)
ref.crop_aliases(alias PK, crop_id FK)
ref.commodities(commodity_id PK, name_en, name_si, name_ta, unit, crop_id NULL FK)
ref.markets(market_id PK, name_en, name_si, name_ta, location geometry(Point,4326), type /*wholesale|retail|economic_centre*/)
ref.seasons(season_id PK /*2025-26-MAHA*/, season_type /*MAHA|YALA*/, start_date, end_date)
```

## wx

```sql
wx.weather_daily(                     -- recent 2 years in Postgres; full history in Parquet
  location_id FK, date, source_id,
  rain_mm, tmax_c, tmin_c, rh_mean_pct, et0_mm, srad_mj_m2, wind_max_ms,
  rain_mm_corrected,                  -- bias-corrected where available
  …provenance, PRIMARY KEY(location_id, date, source_id))
wx.weather_station_daily(station_id, date, rain_mm, tmax_c, tmin_c, rh_pct, …provenance, PRIMARY KEY(station_id,date))
wx.stations(station_id PK, name, type /*synoptic|agromet|rainfall*/, geom, elevation_m)
wx.season_features(                   -- model inputs per DS division per season
  location_id, season_id, rain_total_mm, rain_first30_mm, rain_first60_mm, onset_date,
  longest_dry_spell_days, heavy_rain_days, heat_days, tmax_mean, tmin_mean, et0_total_mm,
  water_balance_mm, rain_anomaly_pct, rain_anomaly_z, enso_oni_mean, iod_mean,
  PRIMARY KEY(location_id, season_id))
wx.climate_indices(index_name /*oni|iod*/, month date, value, …provenance, PRIMARY KEY(index_name, month))
wx.seasonal_outlooks(outlook_id PK, season_id, region /*zone or district*/, issued_date,
  p_below, p_normal, p_above, …provenance)
wx.forecast_cache(location_id, fetched_at, payload jsonb, PRIMARY KEY(location_id))
wx.alerts(alert_id PK, location_ids text[], type, severity, starts_at, ends_at, title_en, title_si, title_ta, body_*, …provenance)
```

## agri

```sql
agri.crop_stats(                      -- official yields/extents (labels)
  district_id FK, season_id FK, crop_id FK, irrigation_type /*major|minor|rainfed|all*/,
  sown_ha, harvested_ha, yield_kg_ha, production_t,
  …provenance, PRIMARY KEY(district_id, season_id, crop_id, irrigation_type))
agri.crop_plans(district_id, season_id, crop_id, target_sown_ha, target_production_t, …provenance,
  PRIMARY KEY(district_id, season_id, crop_id))
agri.crop_calendar(id PK, crop_id, variety_group, zone_group, season_type, sow_start_doy, sow_end_doy,
  duration_days, water_need_class, …provenance)
agri.crop_suitability(crop_id, aez_code, season_type, suitability /*recommended|possible|not_recommended*/,
  notes_en, notes_si, notes_ta, …provenance, PRIMARY KEY(crop_id, aez_code, season_type))
agri.crop_requirements(crop_id PK, t_opt_min, t_opt_max, t_abs_min, t_abs_max,
  rain_opt_min_mm, rain_opt_max_mm, elev_min_m, elev_max_m, waterlogging_tolerance, drought_tolerance, …provenance)
agri.fertilizer_recommendations(
  rec_id PK, crop_id, variety_age_class NULL /*e.g. 3-3.5 month rice*/, zone_group /*wet|intermediate_dry|AEZ code*/,
  irrigation_type NULL, application_timing /*basal|2wk|4wk|6wk|...*/, fertilizer /*urea|tsp|mop|...*/,
  amount_kg_per_acre, amount_kg_per_ha,
  soil_test_nutrient NULL /*P|K*/, soil_test_min NULL, soil_test_max NULL, soil_test_unit NULL,
  notes_en, notes_si, notes_ta,
  source_url, source_page, publication_year, entered_by, verified_by NOT NULL, verified_at,
  …provenance)
```

## econ

```sql
econ.prices_daily(market_id, commodity_id, date, price_type /*wholesale|retail|producer*/,
  price_rs_per_kg, …provenance, PRIMARY KEY(market_id, commodity_id, date, price_type))
econ.price_notes(date, market_id NULL, commodity_id NULL, text_en, supply_area_names text[], …provenance)
econ.price_seasonality(commodity_id, market_id, price_type, month, p10, p50, p90, n_years,
  base_month /*deflation base*/, computed_at, PRIMARY KEY(commodity_id, market_id, price_type, month))
econ.price_indices(index_name /*ccpi|ncpi|fertilizer*/, month, value, …provenance, PRIMARY KEY(index_name, month))
econ.input_prices(input /*urea_50kg|tsp_50kg|mop_50kg|labour_day|...*/, month, price_rs, region NULL, …provenance)
econ.cost_of_cultivation(
  coc_id PK, crop_id, district_id, season_id, irrigation_type,
  survey_season_id, cost_items jsonb /*{labour_rs:…, machinery_rs:…, seed_rs:…, fertilizer_rs:…, agrochem_rs:…, other_rs:…}*/,
  quantities jsonb /*{labour_days:…, urea_kg:…, …}*/,
  total_cost_rs_per_ha, yield_kg_ha, unit_cost_rs_per_kg, breakeven_yield_kg_ha,
  price_reference_month, is_adjusted boolean, …provenance)
econ.farmgate_factors(commodity_id, district_id NULL, factor, valid_from, …provenance)
```

## evt

```sql
evt.events(event_id PK, event_type, start_date, end_date, severity, crops_affected text[],
  quantities jsonb, summary_en, summary_si, summary_ta, review_status /*pending|approved|rejected*/,
  reviewed_by, reviewed_at, confidence, …provenance)
evt.event_locations(event_id FK, level /*district|ds|gn*/, target_id, PRIMARY KEY(event_id, level, target_id))
evt.event_sources(event_id FK, url, publisher, published_at, quote, PRIMARY KEY(event_id, url))
```

## ml

```sql
ml.models(model_id PK, name /*yield_risk|price_season*/, version, crop_id NULL, trained_at, train_seasons text[],
  features text[], metrics jsonb, baseline_metrics jsonb, status /*candidate|live|retired|rejected*/, artifact_uri, notes)
ml.predictions(                      -- precomputed per DS division
  model_id FK, location_id, season_id, crop_id, scenario /*dry|normal|wet|weighted*/,
  yield_p10, yield_p50, yield_p90, risk_level /*low|medium|high*/, reasons jsonb /*[{code, value, direction}]*/,
  PRIMARY KEY(model_id, location_id, season_id, crop_id, scenario))
ml.economics(                         -- precomputed per DS division
  location_id, season_id, crop_id, cost_rs_per_acre, revenue_p10, revenue_p50, revenue_p90,
  profit_p10, profit_p50, profit_p90, breakeven_yield_kg_acre, price_basis jsonb, computed_at,
  PRIMARY KEY(location_id, season_id, crop_id))
ml.location_summary(location_id, season_id, payload jsonb, computed_at, PRIMARY KEY(location_id, season_id))
```

## app (privacy-sensitive — see docs/09)

```sql
app.users(user_id uuid PK, created_at, preferred_language, home_location_id, deleted_at)          -- no phone here
app.user_contacts(user_id PK FK, phone_e164_encrypted bytea, phone_hash text UNIQUE, verified_at)  -- separate, encrypted, restricted role
app.consents(consent_id PK, user_id, consent_version, purpose /*farm_record|aggregate_research|notifications*/,
  granted boolean, language, granted_at, withdrawn_at)
app.farms(farm_id PK, user_id, location_id, gn_id NULL, area_acres, irrigation_type, created_at)
app.farmer_reports(
  report_id PK, user_id, farm_id, season_id, crop_id, variety, area_acres,
  planting_date, harvest_date, quantity_kg, sold_quantity_kg, sale_price_rs_per_kg, buyer_type /*collector|market|mill|paddy_marketing_board|other*/,
  sale_date, inputs jsonb /*{urea_kg:…, cost_rs:…}*/, entry_channel /*app|officer|whatsapp*/,
  quality_score numeric, quality_flags text[], status /*active|flagged|rejected*/, created_at, updated_at)
app.report_aggregates(           -- the ONLY farmer data the public app/model reads
  level /*district|aez|ds*/, target_id, season_id, crop_id, metric /*yield_kg_acre|price_rs_kg|planting_doy*/,
  n_reporters, p25, p50, p75, computed_at,
  PRIMARY KEY(level, target_id, season_id, crop_id, metric))  -- rows only where n_reporters >= 5
app.notifications(user_id, topic, enabled, PRIMARY KEY(user_id, topic))
app.feedback(feedback_id PK, user_id NULL, screen, rating, text, created_at)
```

## Roles & security

- `app_public` (API read role): read `geo`, `wx`, `agri`, `econ`, `evt` (approved only), `ml`, `app.report_aggregates`. **No access** to `app.farmer_reports`, `app.user_contacts`.
- `app_user_rw`: row-level security so a user reads/writes only their own `app.farms`, `app.farmer_reports`.
- `contacts_admin`: only role that can decrypt `user_contacts` (OTP/notifications service).
- Supabase: enable RLS on all `app.*` tables.
