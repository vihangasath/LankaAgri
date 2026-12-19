from datetime import date

import numpy as np
import pandas as pd

from ml.features import season_features as sf


def _daily(rain: list[float], tmax: float = 30.0) -> pd.DataFrame:
    idx = pd.date_range("2024-10-01", periods=len(rain), freq="D")
    return pd.DataFrame({"rain_mm": rain, "tmax_c": tmax, "tmin_c": 22.0, "et0_mm": 4.0}, index=idx)


def test_longest_run() -> None:
    assert sf.longest_run(np.array([1, 1, 0, 1, 1, 1, 0], dtype=bool)) == 3


def test_basic_features() -> None:
    rain = [0.0] * 20 + [30.0] + [0.0] * 69  # 90 days, one 30 mm day
    f = sf.season_features(_daily(rain), date(2024, 10, 1), date(2024, 12, 29))
    assert f["complete"] is True
    assert f["rain_total_mm"] == 30.0 and f["rain_first30_mm"] == 30.0
    assert f["longest_dry_spell_days"] == 69
    assert f["heavy_rain_days"] == 0 and f["heat_days"] == 0
    assert f["water_balance_mm"] == 30.0 - 4.0 * 90


def test_missing_days_give_nan_not_guess() -> None:
    d = _daily([1.0] * 90)
    d.iloc[10:30, 0] = np.nan  # 20 missing days > 5 %
    f = sf.season_features(d, date(2024, 10, 1), date(2024, 12, 29))
    assert f["complete"] is False and np.isnan(f["rain_total_mm"])  # type: ignore[arg-type]


def test_onset_found_and_rejected_by_dry_spell() -> None:
    wet = [0.0] * 5 + [10.0, 10.0, 10.0, 0.0, 0.0] + [2.0] * 40  # onset at day 5 (25+ mm window), steady rain after
    assert sf.onset_date(_daily(wet)) == date(2024, 10, 6)
    false_start = [0.0] * 5 + [10.0, 10.0, 10.0, 0.0, 0.0] + [0.0] * 15 + [5.0] * 30  # 15 dry days follow -> reject
    got = sf.onset_date(_daily(false_start))
    assert got is None or got > date(2024, 10, 6)


def test_onset_not_guessed_without_followup() -> None:
    assert sf.onset_date(_daily([10.0] * 5 + [0.0] * 5)) is None


def test_anomalies_use_baseline_only() -> None:
    rows = [{"start_year": y, "season_type": "MAHA", "rain_total_mm": 500.0 + (y % 3) * 50} for y in range(1991, 2021)]
    rows.append({"start_year": 2024, "season_type": "MAHA", "rain_total_mm": 800.0})
    f = sf.add_anomalies(pd.DataFrame(rows))
    last = f.iloc[-1]
    assert last["rain_anomaly_pct"] > 40 and last["rain_anomaly_z"] > 3


def test_oni_season_mean() -> None:
    oni = pd.DataFrame(
        {"month": pd.to_datetime(["2024-10-01", "2024-11-01", "2024-12-01"]).date, "value": [1.0, 2.0, 3.0]}
    )
    assert sf.oni_season_mean(oni, date(2024, 10, 1), date(2024, 12, 31)) == 2.0
    assert np.isnan(sf.oni_season_mean(oni, date(2024, 10, 1), date(2025, 1, 31)))
