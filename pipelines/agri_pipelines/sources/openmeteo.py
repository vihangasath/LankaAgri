"""Open-Meteo archive (history) and forecast. CC BY 4.0 attribution; free for non-commercial use only.

Parsers are pure functions over the JSON payload so they can be tested with saved real responses.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

HISTORY_GAP_S = 20.0  # long-range requests are weighted heavily by Open-Meteo; keep well under the per-minute limit
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

ARCHIVE_DAILY = (
    "precipitation_sum,temperature_2m_max,temperature_2m_min,relative_humidity_2m_mean,"
    "et0_fao_evapotranspiration,shortwave_radiation_sum,wind_speed_10m_max"
)
FORECAST_DAILY = (
    "precipitation_sum,precipitation_probability_max,temperature_2m_max,temperature_2m_min,wind_speed_10m_max"
)

_ARCHIVE_COLS = {
    "precipitation_sum": "rain_mm",
    "temperature_2m_max": "tmax_c",
    "temperature_2m_min": "tmin_c",
    "relative_humidity_2m_mean": "rh_mean_pct",
    "et0_fao_evapotranspiration": "et0_mm",
    "shortwave_radiation_sum": "srad_mj_m2",
    "wind_speed_10m_max": "wind_max_ms",
}
_FORECAST_COLS = {
    "precipitation_sum": "rain_mm",
    "precipitation_probability_max": "rain_prob_pct",
    "temperature_2m_max": "tmax_c",
    "temperature_2m_min": "tmin_c",
    "wind_speed_10m_max": "wind_max_ms",
}


def _wind_to_ms(values: pd.Series, unit: str) -> pd.Series:
    factors = {"m/s": 1.0, "km/h": 1 / 3.6, "kn": 0.514444, "mp/h": 0.44704}
    if unit not in factors:
        raise ValueError(f"unknown wind unit {unit!r}")
    return values * factors[unit]


def _parse_daily(payload: dict[str, Any], colmap: dict[str, str]) -> pd.DataFrame:
    daily = payload["daily"]
    units = payload.get("daily_units", {})
    df = pd.DataFrame({"date": pd.to_datetime(daily["time"]).date})
    for src, dst in colmap.items():
        if src not in daily:
            raise KeyError(f"missing variable {src} in Open-Meteo response")
        col = pd.Series(daily[src], dtype="float64")
        if src.startswith("wind_speed"):
            col = _wind_to_ms(col, units.get(src, "km/h"))
        df[dst] = col
    return df


def parse_archive(payload: dict[str, Any]) -> pd.DataFrame:
    """Daily weather in internal SI units (mm, degC, %, MJ/m2, m/s). Nulls stay null (rule 1)."""
    return _parse_daily(payload, _ARCHIVE_COLS)


def parse_forecast(payload: dict[str, Any]) -> pd.DataFrame:
    return _parse_daily(payload, _FORECAST_COLS)


def load_archive_file(path: Path) -> pd.DataFrame:
    return parse_archive(json.loads(path.read_text()))


def ingest_location(location_id: str, lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    """Download (cached raw) + parse + validate daily history for one DS-division point."""
    from agri_pipelines.raw import fetch_raw
    from agri_pipelines.validate import schemas

    params = {
        "latitude": f"{lat}",
        "longitude": f"{lon}",
        "start_date": start,
        "end_date": end,
        "daily": ARCHIVE_DAILY,
        "timezone": "Asia/Colombo",
        "wind_speed_unit": "ms",
    }
    path = fetch_raw(
        "openmeteo_archive",
        ARCHIVE_URL,
        f"{location_id}_{start}_{end}.json",
        params=params,
        min_gap_s=HISTORY_GAP_S,
    )
    df = load_archive_file(path)
    schemas.weather_daily.validate(df)
    return df
