# URL status (docs/01)

Checked 2026-12-19 17:15 UTC by `python -m agri_pipelines.urlcheck`.

| URL | Result |
|---|---|
| https://www.chc.ucsb.edu/data/chirps | 200 |
| https://data.chc.ucsb.edu/products/ | 429 |
| https://cds.climate.copernicus.eu | 200 |
| https://open-meteo.com/en/docs/historical-weather-api | 200 |
| https://archive-api.open-meteo.com/v1/archive | 400 |
| https://open-meteo.com/en/docs | 200 |
| https://api.open-meteo.com/v1/forecast | 400 |
| https://power.larc.nasa.gov | 200 |
| https://power.larc.nasa.gov/api/temporal/daily/point | 404 |
| https://www.meteo.gov.lk | 200 |
| https://www.statistics.gov.lk/abstract2021/CHAP1/1.6 | 200 |
| https://www.cpc.ncep.noaa.gov | 200 |
| https://iri.columbia.edu | 200 |
| https://data.humdata.org/dataset/cod-ab-lka | 202 |
| https://doa.gov.lk/nrmc-downloads/ | 200 |
| https://soilgrids.org | 200 |
| https://www.statistics.gov.lk/Agriculture/StaticalInformation/PaddyStatistics | 200 |
| https://www.statistics.gov.lk/Agriculture/StaticalInformation/SeasonalCrops | 200 |
| https://www.statistics.gov.lk/Agriculture/StaticalInformation/new | 200 |
| https://data.gov.lk | error: ConnectError |
| https://fews.net | 200 |
| https://help.fews.net/fde/sri-lanka-data-book | 404 |
| https://agrimin.gov.lk/wp-content/uploads/2026/01/Cpp-Final-Data-2026-pdf.pdf | 200 |
| https://doa.gov.lk/wp-content/uploads/2020/05/AgstatBK.pdf | 200 |
| https://dl-doa.nsf.gov.lk | error: ConnectError |
| https://doa.gov.lk | 200 |
| https://www.harti.gov.lk | 200 |
| https://dl-harti.nsf.gov.lk | error: ConnectError |
| https://doa.gov.lk/rrdi_fertilizerrecomendation | 200 |
| https://doa.gov.lk/?p=32294 | 200 |
| https://doa.gov.lk/?p=177109 | 200 |
| https://doa.gov.lk/wp-content/uploads/2020/05/Soiltest_english.pdf | 200 |
| https://dl.nsf.gov.lk/handle/1/16316 | 200 |
| https://doa.gov.lk/?p=31200 | 200 |
| https://doa.gov.lk/wp-content/uploads/2020/05/CostofCulti_08_26.pdf | 200 |
| https://www.statistics.gov.lk | 200 |
| https://www.statistics.gov.lk/abstract2024/chapter5 | 200 |
| https://www.dmc.gov.lk | 200 |
| https://api.reliefweb.int | 400 |

## How to read this (manual notes, 2026-12-19)

- **200** = page/file reachable. **400** on bare API endpoints = reachable but needs query parameters (expected).
  Open-Meteo archive + forecast and the NOAA ONI table were additionally fetched with real parameters and parsed
  (see `tests/sources/fixtures/`).
- **Needs follow-up (not verified):**
  - `data.chc.ucsb.edu/products/` — 429 (rate limited by the server). Retry later with a longer gap before CHIRPS work.
  - `help.fews.net/fde/sri-lanka-data-book` — 404; the page moved. Find the new location before relying on FEWS NET.
  - `data.gov.lk`, `dl-doa.nsf.gov.lk`, `dl-harti.nsf.gov.lk` — connection errors from this machine; could be transient
    or blocked. Re-check from another network.
  - `power.larc.nasa.gov/api/temporal/daily/point` — 404 without parameters; test with a real request before use.
  - `data.humdata.org/dataset/cod-ab-lka` — 202 (accepted, page deferred); fetch the resource list via the HDX API next.
- Run again: `PYTHONPATH=pipelines .venv/bin/python -m agri_pipelines.urlcheck`
