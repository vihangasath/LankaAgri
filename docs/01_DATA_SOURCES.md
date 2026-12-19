# 01 — Data Sources Catalogue

> Every dataset the project uses. **Verify each URL before relying on it** (government sites move files often) and update this file when something changes. Status column: ✅ verified working, ⚠️ needs verification, 🔒 needs login / API key / formal request, 💰 may cost money.

Conventions: `source_id` (left column) is the key used in the `data_sources` table and in `pipelines/sources/<source_id>.py`.

---

## A. Weather and climate

| source_id | Dataset | What it gives | Granularity / coverage | Format & access | Update | Status / notes |
|---|---|---|---|---|---|---|
| `chirps` | **CHIRPS** daily rainfall (Climate Hazards Center, UCSB) — https://www.chc.ucsb.edu/data/chirps , files at https://data.chc.ucsb.edu/products/ | Daily rainfall (satellite + gauge blend) | ~0.05° (~5.5 km), 1981 → near present | NetCDF / GeoTIFF, free, no login | Final data ~3 weeks after month end; preliminary sooner | ⚠️ Check whether CHIRPS v3 is available and prefer it; otherwise v2.0. **Primary historical rainfall.** |
| `era5land` | **ERA5-Land** reanalysis (Copernicus Climate Data Store) — https://cds.climate.copernicus.eu , dataset `reanalysis-era5-land` | Hourly 2 m temperature, dewpoint (→ humidity), precipitation, solar radiation, wind, soil moisture, evaporation | 0.1° (~9 km), 1950 → ~5 days ago | NetCDF/GRIB via `cdsapi` Python client | Daily (5-day lag) | 🔒 Free account + API key; accept licence (attribution required). **Primary historical temperature/humidity/radiation.** |
| `openmeteo_archive` | **Open-Meteo Historical Weather API** — https://open-meteo.com/en/docs/historical-weather-api (endpoint `https://archive-api.open-meteo.com/v1/archive`) | Daily/hourly temp, rain, humidity, ET0, radiation, wind at any lat/lon (ERA5-based) | ~9–25 km, 1940 → present | JSON/CSV over HTTP, no key | Daily | ✅ Easiest way to start. Free for **non-commercial** use (CC BY 4.0 attribution); commercial use needs a paid plan 💰. Good fallback if CDS is slow. |
| `openmeteo_forecast` | **Open-Meteo Forecast API** — https://open-meteo.com/en/docs (endpoint `https://api.open-meteo.com/v1/forecast`) | 7–16 day hourly/daily forecast: rain, rain probability, temp, wind, humidity | Point (best-model blend) | JSON, no key | Hourly | ✅ **Live forecast for the app.** Same licence notes as above. |
| `nasa_power` | **NASA POWER** — https://power.larc.nasa.gov (API `https://power.larc.nasa.gov/api/temporal/daily/point`) | Daily agro-climatology: temp, RH, radiation, rain, wind | 0.5° × 0.625°, 1981 → present | JSON/CSV, no key | Daily (few days lag) | ✅ Cross-check / backup source. Coarser. |
| `metdept_stations` | **Department of Meteorology, Sri Lanka** — https://www.meteo.gov.lk | Station daily rainfall & temperature; daily rainfall reports; weather/agromet advisories; official warnings | ~20+ main stations + many rainfall stations | Website PDFs/tables; long daily records by **formal request** | Daily | 🔒 Write to the Met Dept early to request historical daily station data (explain non-profit/student purpose). Used for **validation and bias correction** of gridded data, and for **official warnings** in the app. |
| `metdept_seasonal` | Met Dept seasonal / monthly outlooks (same site) | Expected rainfall tercile (below/normal/above) for coming months | Region / zone level | PDF / web text | Monthly | ⚠️ Parse manually or semi-automatically into `seasonal_outlooks`. |
| `dcs_abstract_climate` | DCS Statistical Abstract, Chapter 1 (climate tables) — e.g. https://www.statistics.gov.lk/abstract2021/CHAP1/1.6 | Annual & monthly rainfall and temperature at main stations | Station, yearly tables | HTML tables | Yearly | ✅ Free cross-check of station monthly totals. |
| `enso_oni` | **NOAA CPC Oceanic Niño Index** — https://www.cpc.ncep.noaa.gov (ONI table) | ENSO state (El Niño / La Niña) monthly | Global index, 1950 → present | Text table | Monthly | ✅ Model feature + seasonal scenario input. |
| `iri_seasonal` | **IRI seasonal climate forecasts** — https://iri.columbia.edu | Probabilistic 3-month rainfall/temperature forecasts | ~1–2.5° grid | Data library (NetCDF) / maps | Monthly | ⚠️ Optional second seasonal outlook; use for scenario weights if Met Dept outlook is unavailable. |
| `iod_dmi` | Indian Ocean Dipole index (NOAA PSL / BoM) | IOD state | Index | Text | Monthly | ⚠️ Optional model feature (IOD affects Sri Lankan rainfall). |

**Notes**
- Sri Lankan climate: wet zone (> 2,000 mm/yr), intermediate (1,000–2,000 mm), dry zone (< 1,000–1,750 mm depending on classification). October–December is the wettest period island-wide (north-east monsoon + inter-monsoon).
- Gridded data has **no gaps** by construction — it is the base layer. Station data has gaps — see `docs/02`.

---

## B. Geography, zones and soils

| source_id | Dataset | What it gives | Format & access | Status / notes |
|---|---|---|---|---|
| `hdx_admin` | **Sri Lanka – Subnational Administrative Boundaries** (OCHA / Survey Department), HDX — https://data.humdata.org/dataset/cod-ab-lka | Admin levels 0–4: country, 9 provinces, 25 districts, DS divisions, GN divisions; P-codes; gazetteer (`LKA_AdminBoundaries_TabularData.xlsx`) | Shapefile / GeoJSON / XLSX, public | ✅ **Spine of the location table.** Use P-codes as stable keys. |
| `doa_aez` | **Agro-Ecological Zone map**, DOA Natural Resources Management Centre — https://doa.gov.lk/nrmc-downloads/ | AEZ polygons/regions (e.g. DL1b, IM3a, WU2) | Map download (likely image/PDF; may need GIS file by request) | ⚠️ If only an image/PDF is available: request the shapefile from NRMC (nrmc@doa.gov.lk) **or** digitise (georeference + trace in QGIS) — see `docs/02` §B. |
| `soilgrids` | **SoilGrids** (ISRIC) — https://soilgrids.org | Soil pH, organic carbon, texture, CEC at 250 m | GeoTIFF / WCS, free | ✅ Generic soil context per DS division (not a substitute for a farmer's soil test). |
| `dem` | Copernicus DEM GLO-30 or SRTM | Elevation, slope | GeoTIFF, free | ✅ Elevation per DS division (up-country vs low-country, temperature context). |
| `nsdi_lka` | Sri Lanka NSDI / Survey Department | Official boundaries, land use | Portal | ⚠️ Optional, for land-use layers. |

---

## C. Crops: production, yields, plans, calendars

| source_id | Dataset | What it gives | Granularity / coverage | Format & access | Update | Status / notes |
|---|---|---|---|---|---|---|
| `dcs_paddy` | **DCS Paddy Statistics** — https://www.statistics.gov.lk/Agriculture/StaticalInformation/PaddyStatistics | Sown & harvested extent, average yield, production, by district and by irrigation type (major / minor / rainfed), per Maha & Yala | District × season, ~1950s/1979 → 2024/25 Maha | HTML tables + PDFs per season | Each season (with lag) | ✅ **Main yield labels for paddy.** |
| `dcs_seasonal_crops` | **DCS Seasonal (other field) crops** — https://www.statistics.gov.lk/Agriculture/StaticalInformation/SeasonalCrops | Extent & production of maize, onions, chillies, pulses, vegetables etc. | National / district (varies), per season | HTML tables | Each season | ✅ Labels for non-paddy crops; coverage varies by crop. |
| `dcs_new` | DCS agriculture "New" page — https://www.statistics.gov.lk/Agriculture/StaticalInformation/new | Latest releases (e.g. big onion extent & production) | — | HTML / PDF | Ad hoc | ✅ Poll monthly for new releases. |
| `datagovlk` | **Open Data Portal** — https://data.gov.lk (topic: Agriculture and Livelihood) | CSV/Excel versions of DCS & DOA datasets, crop forecasts | Varies | CSV/XLSX/PDF | Ad hoc | ✅ Prefer these CSVs over scraping HTML when available. |
| `fewsnet` | **FEWS NET Data Warehouse** — https://fews.net (Sri Lanka data book: https://help.fews.net/fde/sri-lanka-data-book) | Harmonised DCS crop statistics, ~92 crops | District / season | API / downloads | Periodic | 🔒 Free account may be needed. Useful for cleaned historical series. |
| `agrimin_cpp` | **Ministry of Agriculture – Crop Production Programme** — e.g. https://agrimin.gov.lk/wp-content/uploads/2026/01/Cpp-Final-Data-2026-pdf.pdf | **Planned/target** sown extent & production per district (and admin area) for upcoming Maha & Yala: paddy, OFCs, vegetables, fruits | District / admin area × season | PDF (new file each year) | Yearly (before Maha) | ✅ Powers the "how much land is already planned" feature (anti-herding). |
| `doa_agstat` | **AgStat pocket book**, DOA Socio-Economics & Planning Centre — e.g. https://doa.gov.lk/wp-content/uploads/2020/05/AgstatBK.pdf ; digital library https://dl-doa.nsf.gov.lk | Compiled stats: extents, yields, cost of cultivation summaries, weather summaries, prices | National / district | PDF | Yearly | ✅ Good cross-check and for crops missing elsewhere. |
| `doa_crop_recs` | **DOA crop recommendations / crop calendars / variety guides** — https://doa.gov.lk (Field Crops RDI, Horticultural Crops RDI, Rice RDI pages) | Recommended crops & varieties per zone, sowing windows, durations, water needs | AEZ / zone | Web pages + PDFs (Sinhala/English) | Rarely | ⚠️ Manually compile into `reference/crop_calendar.csv` and `reference/crop_suitability.csv` (see `docs/02` §D). |
| `fao_ecocrop` | **FAO ECOCROP** crop requirements database | Optimal/absolute temperature & rainfall ranges per crop | Crop-level, global | Web / downloadable tables | Static | ⚠️ Fallback for crop climate tolerances when DOA guidance is silent. Mark as `source=ecocrop`. |
| `harti_research` | **HARTI** research reports — https://www.harti.gov.lk ; digital library https://dl-harti.nsf.gov.lk | Crop-specific economics, marketing studies, farm-gate vs retail margins | Study-specific | PDF | Ad hoc | ⚠️ Source for farm-gate price discount estimates. |

---

## D. Fertilizer and soil-test recommendations

| source_id | Dataset | What it gives | Format | Status / notes |
|---|---|---|---|---|
| `doa_rrdi_fert` | **Rice Research & Development Institute fertilizer recommendations** — https://doa.gov.lk/rrdi_fertilizerrecomendation and https://doa.gov.lk/?p=32294 (incl. 2013 recommendations, soil-test-kit based, leaf colour chart based) | Rice fertilizer by zone (wet / intermediate+dry), irrigated vs rainfed, by crop age (weeks), by variety age class; TSP/MOP quantities from soil P & K test values (e.g. https://doa.gov.lk/?p=177109) | HTML tables / PDFs | ✅ **Digitise manually** into `reference/fertilizer_recommendations.csv`, double-checked. |
| `doa_ssfr` | **Site Specific Fertilizer Recommendation using Soil Test Kit** (DOA + FAO, 2018) — https://doa.gov.lk/wp-content/uploads/2020/05/Soiltest_english.pdf | P & K requirements by soil-test class for maize and other food crops, by AEZ | PDF | ✅ Digitise manually. |
| `doa_fert_ofc` | DOA fertilizer recommendations for maize, sorghum, legumes, vegetables, fruit crops (DOA crop pages, HORDI/FCRDI publications; historical: Nagarajah, J. Soil Sci. Soc. Sri Lanka 4:35–43, https://dl.nsf.gov.lk/handle/1/16316) | Basal + top dressing rates per crop | PDF / web | ⚠️ Use the **latest** DOA publication per crop; record publication year. Old papers only as last resort, flagged. |
| `fert_prices` | Fertilizer retail prices — National Fertilizer Secretariat / State fertilizer companies / news | Rs per 50 kg bag of Urea, TSP, MOP | Web / news | ⚠️ Needed to update fertilizer cost in cost-of-cultivation. Manual monthly entry acceptable. |

---

## E. Prices and economics

| source_id | Dataset | What it gives | Granularity | Format & access | Update | Status / notes |
|---|---|---|---|---|---|---|
| `cbsl_daily_prices` | **CBSL Daily Price Report** — URL pattern `https://www.cbsl.gov.lk/sites/default/files/cbslweb_documents/statistics/pricerpt/price_report_YYYYMMDD_e.pdf` (recent years). **Older reports use `price_report_YYYYMMDDe.pdf` (no underscore)**; some older files have other names — discover via the CBSL statistics "Daily Price Report" page. | Wholesale & retail prices (Rs/kg) for vegetables, rice varieties (Samba, Nadu, Kekulu), fish, fruits, other foods at Pettah, Dambulla, Narahenpita, Marandagahamula, Peliyagoda, Negombo; one-line reasons for big moves (e.g. "low supply from Nuwara Eliya") | Market × commodity × working day | PDF, public | Each working day | ✅ **Main price history.** PDF layout changed over the years — write one parser per layout era, test each. The one-line "reason" text is useful for the events catalogue. | **2026-12-19: cbsl.gov.lk returns HTTP 403 to automated clients (also robots.txt). Do not scrape: MANUAL DOWNLOAD / REQUEST ACCESS** (see `agri cbsl-inspect`).
| `harti_prices` | **HARTI Food Commodities Bulletin** (daily/weekly) — https://www.harti.gov.lk | Wholesale/retail prices across economic centres and some producer (farm-gate) prices; published by HARTI (formerly ARTI) since at least the 1990s | Market × commodity | PDF | Daily/weekly | ⚠️ Verify current publication & URL. Valuable for **producer prices** and more markets. Used by WFP market monitors. |
| `doa_coc` | **DOA Cost of Cultivation of Agricultural Crops** (Socio-Economics & Planning Centre) — publications page https://doa.gov.lk/?p=31200 ; sample https://doa.gov.lk/wp-content/uploads/2020/05/CostofCulti_08_26.pdf | Cost of cultivation per ha/acre by input (labour, machinery, seed, fertilizer, agrochemicals), yield, gross & net return, **unit cost and break-even yield**, by crop and district (irrigated / rain-fed) | Crop × district × season | PDF (seasonal volumes; latest listed 2021/22 Maha at time of writing) | Seasonal (with lag) | ✅ Digitise tables. Inflation-adjust to current prices (see `docs/02` §E). |
| `doa_enterprise_budgets` | DOA Crop Enterprise Budgets (paddy & OFC; fruits & floriculture) | Per-crop budgets | National | Printed/PDF (sold for a small fee) | Irregular | 💰 Optional; buy if CoC is missing a pilot crop. |
| `dcs_ccpi` | **Colombo Consumer Price Index (CCPI)** and NCPI — DCS https://www.statistics.gov.lk (Prices section) / CBSL | Monthly inflation index | National | Excel/PDF | Monthly | ✅ Deflator for adjusting old costs & prices. |
| `dcs_coc_tea` etc. | DCS Statistical Abstract Ch. 5 (cost of production, food balance sheet) — https://www.statistics.gov.lk/abstract2024/chapter5 | Agricultural production index, paddy cultivation details | National / district | HTML | Yearly | ✅ Cross-check. |
| `fx_rate` | CBSL exchange rates | LKR/USD | Daily | Web | Daily | ✅ Only if import-price context is needed. |

---

## F. Extreme events, disasters and news (event catalogue — "what actually happened")

Used to build an **events table** (floods, droughts, cyclones, landslides, pest outbreaks, market disruptions) with dates, places, severity and source links. Used for: alerts history in the UI, explaining anomalous seasons in the model, and **sanity-checking** weather data in periods where stations are missing. **Not** used to invent numeric weather values. See `docs/02` §F.

| source_id | Source | What it gives | Access | Notes |
|---|---|---|---|---|
| `dmc_sitreps` | **Disaster Management Centre** situation reports — https://www.dmc.gov.lk | Affected districts/DS divisions, people affected, dates, event type | PDF/web | ⚠️ Best official structured source of disaster impact. |
| `reliefweb` | **ReliefWeb API** — https://api.reliefweb.int | Disaster records & reports for Sri Lanka | JSON API, free (appname parameter) | ✅ |
| `desinventar` | DesInventar Sri Lanka disaster loss database (UNDRR) | Historical disaster records by DS division | Web / downloads | ⚠️ Verify availability; excellent historical coverage if accessible. |
| `emdat` | EM-DAT (CRED) | Major disasters | Free account | 🔒 |
| `gdelt` | GDELT event/news database | News article metadata by location & theme | BigQuery / API | ⚠️ Optional for broad news discovery. |
| `news_sites` | Sri Lankan news: Daily Mirror, Daily FT, Ada Derana, The Morning, Sunday Times, Lankadeepa (Sinhala), Virakesari (Tamil) | Reports of floods, droughts, crop damage, price spikes, pest attacks (e.g. fall armyworm) | Web (respect each site's terms; prefer RSS) | Extract with an LLM into structured events, always with URL; human review before use (see `docs/02` §F). |
| `cbsl_price_reasons` | The reason lines inside CBSL daily price reports | Supply disruptions by area and date | From `cbsl_daily_prices` parser | Free side-product. |

---

## G. Farmer-reported data (our own)

| source_id | Source | Notes |
|---|---|---|
| `farmer_reports` | Reports submitted in the app: crop, variety, area, planting date, harvest date, quantity, sale price, buyer type, inputs | See `docs/09`. Aggregated & anonymised before any use; quality-scored; never shown below k = 5 reporters. |

---

## H. Datasets to NOT use as Sri Lankan data

- **Kaggle "Crop Recommendation Dataset"** (N, P, K, temperature, humidity, pH, rainfall → crop label). It is Indian-origin and appears partly synthetic. May be used only to prototype UI/model code in `fixtures/`, never presented as Sri Lankan or used in production.
- Any dataset without a traceable original publisher.

---

## I. Access requests to send in Phase 0 (templates in `docs/11_ROADMAP.md`)

1. Department of Meteorology — historical daily station data (rain, Tmax, Tmin, RH) for all stations, 1981 → present.
2. DOA NRMC — AEZ map as GIS shapefile.
3. DOA SEPC — latest Cost of Cultivation volumes (digital tables if available).
4. DCS Agriculture & Environment Statistics Division — machine-readable district-season series for paddy and other field crops.
5. HARTI — producer/farm-gate price series for pilot crops.
6. Copernicus CDS — create account & API key (self-service).
