# 06 — Backend API (FastAPI)

## 1. Principles
- **Read-mostly and precomputed.** Heavy work (models, economics) runs in batch after each data update and writes `ml.*` tables. The API mainly reads.
- **Small responses** for low-bandwidth phones: one `/summary` call per screen, gzip, ETag/Cache-Control headers.
- **Language-aware**: `Accept-Language: si|ta|en` or `?lang=`; API returns translated labels where text comes from the DB, and reason **codes** that the client translates.
- Every numeric block includes `as_of` and `sources[]` (source_id, url, is_estimated).

## 2. Endpoints (v1)

### Locations
| Method | Path | Notes |
|---|---|---|
| GET | `/v1/locations/search?q=` | Fuzzy search DS divisions/GN divisions in all three languages (pg_trgm). |
| GET | `/v1/locations/nearest?lat=&lon=` | Point-in-polygon → DS division (and GN). Coordinates are **not stored**. |
| GET | `/v1/locations/{location_id}` | Name, district, AEZ (+ boundary note), elevation, climatic zone, soil summary. |

### Home / summary
| GET | `/v1/locations/{id}/summary?season=current` | One payload for the home screen: forecast (next 7 days), active alerts, season card (top suitable crops with risk), price highlights, data freshness. Read from `ml.location_summary` + forecast cache. |

### Weather
| GET | `/v1/weather/{id}/forecast` | Open-Meteo forecast, cached 1 h per location; adds farming hints (e.g. "heavy rain expected — delay fertilizer application"). Hint rules in `api/rules/weather_hints.py`. |
| GET | `/v1/weather/{id}/history?from=&to=&agg=day|month|season` | From Parquet/DuckDB or `wx.weather_daily`. |
| GET | `/v1/weather/{id}/season-progress?season=` | Rain so far vs normal, onset status, dry spell so far. |
| GET | `/v1/alerts?location_id=` | Active Met Dept / DMC alerts + our derived alerts. |

### Crops
| GET | `/v1/crops` | Crop list with names (si/ta/en). |
| GET | `/v1/locations/{id}/crops?season=` | L1 suitability + L2 risk for each crop (sorted alphabetically or by suitability class — **not** by profit). |
| GET | `/v1/locations/{id}/crops/{crop_id}?season=` | Crop detail: calendar, sowing window, yield range, risk & reasons, district history chart data, events in area. |

### Fertilizer
| GET | `/v1/fertilizer?crop_id=&location_id=&irrigation=&variety_age_class=&soil_p=&soil_k=` | Returns schedule rows from verified `agri.fertilizer_recommendations`. If no verified match → `{available:false, message_code:"ASK_AI_OFFICER"}`. Converts to kg per acre and per the farmer's farm size if given. |

### Economics & prices
| GET | `/v1/locations/{id}/economics/{crop_id}?season=` | From `ml.economics`: cost, revenue & profit p10/p50/p90, break-even yield & price, crowding indicator, price basis. |
| GET | `/v1/prices?commodity_id=&market_id=&from=&to=` | Daily series (real + flagged estimates). |
| GET | `/v1/prices/{commodity_id}/seasonality?market_id=` | Monthly bands (L3). |
| GET | `/v1/prices/latest?location_id=` | Latest prices at markets relevant to the location (nearest economic centre + Colombo). |

### Events
| GET | `/v1/locations/{id}/events?from=` | Approved events affecting the location's DS/district. |

### Farmer data (auth required — see docs/09)
| POST | `/v1/auth/otp/request`, `/v1/auth/otp/verify` | Phone OTP; rate-limited. 💰 SMS costs. |
| GET/PUT | `/v1/me` | Language, home location, notification topics. |
| POST | `/v1/me/consents` | Record consent version & purposes. Reports rejected without `farm_record` consent. |
| CRUD | `/v1/me/farms` | Farm location (DS/GN), area, irrigation. |
| CRUD | `/v1/me/reports` | Planting / harvest / sale reports. Accepts `client_id` (UUID) for idempotent offline sync. |
| GET | `/v1/me/records?season=` | Personal farm record: costs, income, profit per season. |
| GET | `/v1/me/export` | Download own data (JSON/CSV). |
| DELETE | `/v1/me` | Delete account and personal data (soft-delete → hard-delete job within 30 days; aggregates already computed stay, as they're anonymous). |
| GET | `/v1/community/{location_id}/prices?crop_id=` | Aggregated farmer-reported prices (only k ≥ 5). |

### Admin (role `admin`)
| GET | `/v1/admin/pipeline-runs`, `/v1/admin/freshness` | Pipeline status. |
| GET/POST | `/v1/admin/events/review` | Approve/reject LLM-extracted events. |
| GET/POST | `/v1/admin/reports/flagged` | Review flagged farmer reports. |
| POST | `/v1/admin/seasonal-outlook` | Manual entry of Met Dept outlook. |
| GET/POST | `/v1/admin/models` | View candidates, promote/rollback (manual override). |

## 3. Precomputation
After any data/model update, `ml/precompute.py` writes for every DS division and current + next season:
- `ml.predictions` (all crops × scenarios), `ml.economics`, and `ml.location_summary.payload` (exact JSON the home screen needs, per language).
~330 divisions × 5–20 crops × 4 scenarios → a few thousand rows; runs in minutes.

## 4. Non-functional
- p95 latency < 300 ms for precomputed endpoints.
- Rate limiting (slowapi): public 60 req/min/IP; OTP 3 req/hour/phone.
- Structured logging (no phone numbers or exact coordinates in logs).
- OpenAPI spec auto-generated → TypeScript client generated for web/mobile (`openapi-typescript`).
- Health: `/healthz`, `/readyz` (DB + cache).
- Tests: pytest + httpx AsyncClient; contract tests against the OpenAPI schema.

## 5. Layout
```
api/
├── main.py
├── routers/ (locations.py, weather.py, crops.py, fertilizer.py, economics.py, prices.py, events.py, me.py, admin.py, auth.py)
├── rules/weather_hints.py
├── services/ (forecast.py, otp.py, aggregates.py)
├── db.py, models.py (SQLAlchemy), schemas.py (Pydantic)
├── i18n/ (reason_codes.yaml)
└── tests/
```
