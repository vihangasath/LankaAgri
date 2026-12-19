import json
from pathlib import Path

import pandas as pd
import pytest
from agri_pipelines.sources import openmeteo
from agri_pipelines.validate import schemas

FIX = Path(__file__).parent / "fixtures"


def test_archive_parses_and_validates() -> None:
    payload = json.loads((FIX / "openmeteo_archive_anuradhapura_2024-01.json").read_text())
    df = openmeteo.parse_archive(payload)
    assert len(df) == 10
    assert list(df["date"])[0].isoformat() == "2024-01-01"
    assert df.loc[0, "rain_mm"] == pytest.approx(payload["daily"]["precipitation_sum"][0])
    schemas.weather_daily.validate(df)


def test_wind_converted_from_kmh_to_ms() -> None:
    payload = json.loads((FIX / "openmeteo_archive_anuradhapura_2024-01.json").read_text())
    assert payload["daily_units"]["wind_speed_10m_max"] == "km/h"
    df = openmeteo.parse_archive(payload)
    assert df.loc[0, "wind_max_ms"] == pytest.approx(payload["daily"]["wind_speed_10m_max"][0] / 3.6)


def test_missing_variable_fails_loudly() -> None:
    payload = json.loads((FIX / "openmeteo_archive_anuradhapura_2024-01.json").read_text())
    del payload["daily"]["et0_fao_evapotranspiration"]
    with pytest.raises(KeyError):
        openmeteo.parse_archive(payload)


def test_nulls_stay_null() -> None:
    payload = json.loads((FIX / "openmeteo_archive_anuradhapura_2024-01.json").read_text())
    payload["daily"]["precipitation_sum"][3] = None
    df = openmeteo.parse_archive(payload)
    assert pd.isna(df.loc[3, "rain_mm"])


def test_forecast_parses() -> None:
    payload = json.loads((FIX / "openmeteo_forecast_anuradhapura.json").read_text())
    df = openmeteo.parse_forecast(payload)
    assert len(df) == 7
    assert {"rain_mm", "rain_prob_pct", "tmax_c", "tmin_c"} <= set(df.columns)
