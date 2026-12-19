-- Lanka Agri schema (docs/04). Local/dev bootstrap; production changes need human approval + Alembic.
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE SCHEMA IF NOT EXISTS ops; CREATE SCHEMA IF NOT EXISTS ref; CREATE SCHEMA IF NOT EXISTS geo;
CREATE SCHEMA IF NOT EXISTS wx;  CREATE SCHEMA IF NOT EXISTS agri; CREATE SCHEMA IF NOT EXISTS econ;
CREATE SCHEMA IF NOT EXISTS evt; CREATE SCHEMA IF NOT EXISTS ml;  CREATE SCHEMA IF NOT EXISTS app;

-- ops ---------------------------------------------------------------
CREATE TABLE ops.data_sources(
  source_id text PRIMARY KEY, name text NOT NULL, publisher text, url text, licence text,
  access_type text, update_cadence text, max_staleness interval, notes text);
CREATE TABLE ops.estimation_methods(
  method_id text PRIMARY KEY, description text NOT NULL, validation_metric text,
  validation_value numeric, validated_at timestamptz);
CREATE TABLE ops.pipeline_runs(
  run_id uuid PRIMARY KEY DEFAULT gen_random_uuid(), source_id text, cadence text,
  started_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
  status text NOT NULL DEFAULT 'running' CHECK (status IN ('running','success','failed')),
  rows_in int, rows_out int, rows_estimated int, checks_failed jsonb, message text);

-- ref / geo ---------------------------------------------------------
CREATE TABLE geo.provinces(province_id text PRIMARY KEY, name_en text NOT NULL, name_si text, name_ta text,
  geom geometry(MultiPolygon,4326));
CREATE TABLE geo.districts(district_id text PRIMARY KEY, province_id text REFERENCES geo.provinces,
  name_en text NOT NULL, name_si text, name_ta text, is_pilot boolean DEFAULT false, geom geometry(MultiPolygon,4326));
CREATE TABLE geo.aez(aez_code text PRIMARY KEY, zone_group text, description text, rainfall_expectancy_mm numeric,
  geom geometry(MultiPolygon,4326), source_id text, source_url text, retrieved_at timestamptz,
  is_estimated boolean NOT NULL DEFAULT false, estimation_method text REFERENCES ops.estimation_methods);
CREATE TABLE geo.locations(
  location_id text PRIMARY KEY, district_id text REFERENCES geo.districts, name_en text NOT NULL, name_si text, name_ta text,
  centroid geometry(Point,4326), geom geometry(MultiPolygon,4326), area_km2 numeric,
  elevation_mean_m numeric, elevation_min_m numeric, elevation_max_m numeric,
  climatic_zone text CHECK (climatic_zone IN ('wet','intermediate','dry')),
  aez_dominant text REFERENCES geo.aez, aez_overlaps jsonb,
  soil_ph_0_30 numeric, soil_soc_0_30 numeric, soil_clay_pct numeric, soil_sand_pct numeric,
  is_pilot boolean DEFAULT false, is_estimated boolean NOT NULL DEFAULT false, estimation_method text);
CREATE INDEX ON geo.locations USING gist(geom);
CREATE INDEX ON geo.locations USING gin(name_en gin_trgm_ops);
CREATE TABLE geo.gn_divisions(gn_id text PRIMARY KEY, location_id text REFERENCES geo.locations,
  name_en text, name_si text, name_ta text, centroid geometry(Point,4326), geom geometry(MultiPolygon,4326));
CREATE TABLE geo.grid_cells(grid_id text PRIMARY KEY, dataset text CHECK (dataset IN ('chirps','era5land')),
  lon numeric, lat numeric, geom geometry(Polygon,4326));
CREATE TABLE geo.location_grid_weights(location_id text REFERENCES geo.locations, grid_id text REFERENCES geo.grid_cells,
  weight numeric NOT NULL, PRIMARY KEY(location_id, grid_id));
CREATE TABLE ref.admin_aliases(alias text PRIMARY KEY, level text, target_id text);
CREATE TABLE ref.crops(crop_id text PRIMARY KEY, name_en text NOT NULL, name_si text, name_ta text,
  category text CHECK (category IN ('cereal','vegetable','ofc','fruit')), cbsl_commodity_id text, is_pilot boolean DEFAULT false);
CREATE TABLE ref.crop_aliases(alias text PRIMARY KEY, crop_id text REFERENCES ref.crops);
CREATE TABLE ref.commodities(commodity_id text PRIMARY KEY, name_en text, name_si text, name_ta text, unit text,
  crop_id text REFERENCES ref.crops);
CREATE TABLE ref.markets(market_id text PRIMARY KEY, name_en text, name_si text, name_ta text,
  location geometry(Point,4326), type text CHECK (type IN ('wholesale','retail','economic_centre')));
CREATE TABLE ref.seasons(season_id text PRIMARY KEY, season_type text CHECK (season_type IN ('MAHA','YALA')),
  start_date date NOT NULL, end_date date NOT NULL);

-- wx ----------------------------------------------------------------
CREATE TABLE wx.weather_daily(
  location_id text REFERENCES geo.locations, date date, source_id text REFERENCES ops.data_sources,
  rain_mm real CHECK (rain_mm >= 0), tmax_c real, tmin_c real, rh_mean_pct real, et0_mm real,
  srad_mj_m2 real, wind_max_ms real, rain_mm_corrected real,
  source_url text, retrieved_at timestamptz, run_id uuid REFERENCES ops.pipeline_runs,
  is_estimated boolean NOT NULL DEFAULT false, estimation_method text, estimation_inputs jsonb,
  PRIMARY KEY(location_id, date, source_id));
CREATE TABLE wx.stations(station_id text PRIMARY KEY, name text, type text, geom geometry(Point,4326), elevation_m numeric);
CREATE TABLE wx.season_features(location_id text, season_id text REFERENCES ref.seasons,
  rain_total_mm real, rain_first30_mm real, rain_first60_mm real, onset_date date, longest_dry_spell_days int,
  heavy_rain_days int, heat_days int, tmax_mean real, tmin_mean real, et0_total_mm real, water_balance_mm real,
  rain_anomaly_pct real, rain_anomaly_z real, enso_oni_mean real, iod_mean real, PRIMARY KEY(location_id, season_id));
CREATE TABLE wx.climate_indices(index_name text CHECK (index_name IN ('oni','iod')), month date, value real,
  source_id text, source_url text, retrieved_at timestamptz, PRIMARY KEY(index_name, month));
CREATE TABLE wx.seasonal_outlooks(outlook_id bigserial PRIMARY KEY, season_id text REFERENCES ref.seasons, region text,
  issued_date date, p_below real, p_normal real, p_above real, source_id text, source_url text,
  CHECK (abs(p_below + p_normal + p_above - 1) < 0.02));
CREATE TABLE wx.forecast_cache(location_id text PRIMARY KEY, fetched_at timestamptz NOT NULL, payload jsonb NOT NULL);
CREATE TABLE wx.alerts(alert_id bigserial PRIMARY KEY, location_ids text[], type text, severity text,
  starts_at timestamptz, ends_at timestamptz, title_en text, title_si text, title_ta text,
  body_en text, body_si text, body_ta text, source_id text, source_url text, retrieved_at timestamptz);

-- agri --------------------------------------------------------------
CREATE TABLE agri.crop_stats(district_id text REFERENCES geo.districts, season_id text REFERENCES ref.seasons,
  crop_id text REFERENCES ref.crops, irrigation_type text CHECK (irrigation_type IN ('major','minor','rainfed','all')),
  sown_ha numeric, harvested_ha numeric, yield_kg_ha numeric, production_t numeric,
  source_id text NOT NULL, source_url text, retrieved_at timestamptz, run_id uuid,
  is_estimated boolean NOT NULL DEFAULT false, estimation_method text, estimation_inputs jsonb,
  PRIMARY KEY(district_id, season_id, crop_id, irrigation_type),
  CHECK (harvested_ha IS NULL OR sown_ha IS NULL OR harvested_ha <= sown_ha * 1.001));
CREATE TABLE agri.crop_plans(district_id text, season_id text, crop_id text, target_sown_ha numeric,
  target_production_t numeric, source_id text, source_url text, retrieved_at timestamptz,
  PRIMARY KEY(district_id, season_id, crop_id));
CREATE TABLE agri.crop_calendar(id bigserial PRIMARY KEY, crop_id text REFERENCES ref.crops, variety_group text,
  zone_group text, season_type text, sow_start_doy int, sow_end_doy int, duration_days int, water_need_class text,
  source_url text, source_page text, publication_year int, verified_by text);
CREATE TABLE agri.crop_suitability(crop_id text REFERENCES ref.crops, aez_code text, season_type text,
  suitability text CHECK (suitability IN ('recommended','possible','not_recommended')),
  notes_en text, notes_si text, notes_ta text, source_url text, verified_by text,
  PRIMARY KEY(crop_id, aez_code, season_type));
CREATE TABLE agri.crop_requirements(crop_id text PRIMARY KEY REFERENCES ref.crops, t_opt_min real, t_opt_max real,
  t_abs_min real, t_abs_max real, rain_opt_min_mm real, rain_opt_max_mm real, elev_min_m real, elev_max_m real,
  waterlogging_tolerance text, drought_tolerance text, source text, source_url text, verified_by text);
CREATE TABLE agri.fertilizer_recommendations(
  rec_id bigserial PRIMARY KEY, crop_id text NOT NULL REFERENCES ref.crops, variety_age_class text, zone_group text,
  irrigation_type text, application_timing text, fertilizer text NOT NULL,
  amount_kg_per_acre numeric, amount_kg_per_ha numeric,
  soil_test_nutrient text, soil_test_min numeric, soil_test_max numeric, soil_test_unit text,
  notes_en text, notes_si text, notes_ta text,
  source_url text NOT NULL, source_page text, publication_year int NOT NULL, entered_by text,
  verified_by text NOT NULL, verified_at timestamptz NOT NULL);   -- unverified rows cannot be stored

-- econ --------------------------------------------------------------
CREATE TABLE econ.prices_daily(market_id text REFERENCES ref.markets, commodity_id text REFERENCES ref.commodities,
  date date, price_type text CHECK (price_type IN ('wholesale','retail','producer')),
  price_rs_per_kg numeric CHECK (price_rs_per_kg > 0), source_id text NOT NULL, source_url text, retrieved_at timestamptz,
  run_id uuid, is_estimated boolean NOT NULL DEFAULT false, estimation_method text, estimation_inputs jsonb,
  PRIMARY KEY(market_id, commodity_id, date, price_type));
CREATE TABLE econ.price_notes(date date, market_id text, commodity_id text, text_en text, supply_area_names text[],
  source_id text, source_url text);
CREATE TABLE econ.price_seasonality(commodity_id text, market_id text, price_type text, month int CHECK (month BETWEEN 1 AND 12),
  p10 numeric, p50 numeric, p90 numeric, n_years int, base_month date, computed_at timestamptz,
  PRIMARY KEY(commodity_id, market_id, price_type, month));
CREATE TABLE econ.price_indices(index_name text, month date, value numeric, source_id text, source_url text,
  PRIMARY KEY(index_name, month));
CREATE TABLE econ.input_prices(input text, month date, price_rs numeric, region text, source_id text, source_url text);
CREATE TABLE econ.cost_of_cultivation(coc_id bigserial PRIMARY KEY, crop_id text REFERENCES ref.crops,
  district_id text, season_id text, irrigation_type text, survey_season_id text, cost_items jsonb, quantities jsonb,
  total_cost_rs_per_ha numeric, yield_kg_ha numeric, unit_cost_rs_per_kg numeric, breakeven_yield_kg_ha numeric,
  price_reference_month date, is_adjusted boolean DEFAULT false, source_id text, source_url text,
  is_estimated boolean NOT NULL DEFAULT false, estimation_method text);
CREATE TABLE econ.farmgate_factors(commodity_id text, district_id text, factor numeric CHECK (factor > 0 AND factor <= 1),
  valid_from date, source_id text, source_url text, is_estimated boolean NOT NULL DEFAULT true, estimation_method text);

-- evt ---------------------------------------------------------------
CREATE TABLE evt.events(event_id bigserial PRIMARY KEY, event_type text, start_date date, end_date date, severity text,
  crops_affected text[], quantities jsonb, summary_en text, summary_si text, summary_ta text,
  review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending','approved','rejected')),
  reviewed_by text, reviewed_at timestamptz, confidence real, source_id text, estimation_method text);
CREATE TABLE evt.event_locations(event_id bigint REFERENCES evt.events, level text, target_id text,
  PRIMARY KEY(event_id, level, target_id));
CREATE TABLE evt.event_sources(event_id bigint REFERENCES evt.events, url text, publisher text, published_at timestamptz,
  quote text, PRIMARY KEY(event_id, url));

-- ml ----------------------------------------------------------------
CREATE TABLE ml.models(model_id bigserial PRIMARY KEY, name text, version text, crop_id text, trained_at timestamptz,
  train_seasons text[], features text[], metrics jsonb, baseline_metrics jsonb,
  status text CHECK (status IN ('candidate','live','retired','rejected')), artifact_uri text, git_sha text, notes text);
CREATE TABLE ml.predictions(model_id bigint REFERENCES ml.models, location_id text, season_id text, crop_id text,
  scenario text CHECK (scenario IN ('dry','normal','wet','weighted')),
  yield_p10 real, yield_p50 real, yield_p90 real, risk_level text CHECK (risk_level IN ('low','medium','high')),
  reasons jsonb, PRIMARY KEY(model_id, location_id, season_id, crop_id, scenario));
CREATE TABLE ml.economics(location_id text, season_id text, crop_id text, cost_rs_per_acre numeric,
  revenue_p10 numeric, revenue_p50 numeric, revenue_p90 numeric, profit_p10 numeric, profit_p50 numeric, profit_p90 numeric,
  breakeven_yield_kg_acre numeric, price_basis jsonb, computed_at timestamptz,
  PRIMARY KEY(location_id, season_id, crop_id));
CREATE TABLE ml.location_summary(location_id text, season_id text, payload jsonb, computed_at timestamptz,
  PRIMARY KEY(location_id, season_id));

-- app (privacy-sensitive: docs/09) ----------------------------------
CREATE TABLE app.users(user_id uuid PRIMARY KEY DEFAULT gen_random_uuid(), created_at timestamptz DEFAULT now(),
  preferred_language text CHECK (preferred_language IN ('si','ta','en')), home_location_id text, deleted_at timestamptz);
CREATE TABLE app.user_contacts(user_id uuid PRIMARY KEY REFERENCES app.users, phone_e164_encrypted bytea NOT NULL,
  phone_hash text UNIQUE NOT NULL, verified_at timestamptz);
CREATE TABLE app.consents(consent_id bigserial PRIMARY KEY, user_id uuid REFERENCES app.users, consent_version text NOT NULL,
  purpose text CHECK (purpose IN ('farm_record','aggregate_research','notifications')), granted boolean NOT NULL,
  language text, granted_at timestamptz DEFAULT now(), withdrawn_at timestamptz);
CREATE TABLE app.farms(farm_id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid REFERENCES app.users,
  location_id text, gn_id text, area_acres numeric CHECK (area_acres > 0), irrigation_type text, created_at timestamptz DEFAULT now());
CREATE TABLE app.farmer_reports(report_id uuid PRIMARY KEY, user_id uuid REFERENCES app.users, farm_id uuid REFERENCES app.farms,
  season_id text, crop_id text, variety text, area_acres numeric, planting_date date, harvest_date date,
  quantity_kg numeric, sold_quantity_kg numeric, sale_price_rs_per_kg numeric, buyer_type text, sale_date date, inputs jsonb,
  entry_channel text DEFAULT 'app', quality_score numeric, quality_flags text[],
  status text DEFAULT 'active' CHECK (status IN ('active','flagged','rejected')),
  created_at timestamptz DEFAULT now(), updated_at timestamptz DEFAULT now(),
  CHECK (harvest_date IS NULL OR planting_date IS NULL OR harvest_date >= planting_date));
CREATE TABLE app.report_aggregates(level text, target_id text, season_id text, crop_id text, metric text,
  n_reporters int NOT NULL CHECK (n_reporters >= 5),     -- k >= 5 enforced by the database
  p25 numeric, p50 numeric, p75 numeric, computed_at timestamptz,
  PRIMARY KEY(level, target_id, season_id, crop_id, metric));
CREATE TABLE app.notifications(user_id uuid REFERENCES app.users, topic text, enabled boolean, PRIMARY KEY(user_id, topic));
CREATE TABLE app.feedback(feedback_id bigserial PRIMARY KEY, user_id uuid, screen text, rating int, text text, created_at timestamptz DEFAULT now());
ALTER TABLE app.users ENABLE ROW LEVEL SECURITY; ALTER TABLE app.farms ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.farmer_reports ENABLE ROW LEVEL SECURITY; ALTER TABLE app.user_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.consents ENABLE ROW LEVEL SECURITY;
