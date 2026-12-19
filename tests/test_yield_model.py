"""Synthetic data is allowed in tests only (CLAUDE.md rule 4): these check mechanics, not agronomy."""

import numpy as np
import pandas as pd
import pytest

from ml import registry
from ml.yield_risk import dataset, evaluate
from ml.yield_risk.evaluate import Metrics


def _panel(n_districts: int = 12, n_years: int = 14, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(n_districts):
        base = 3000 + 100 * d
        for y in range(n_years):
            rain_z = rng.normal()
            rows.append(
                {
                    "location_id": f"D{d}", "season_id": f"{2010 + y}-YALA", "season_type": "YALA",
                    "start_date": pd.Timestamp(2010 + y, 4, 1), "start_year": 2010 + y,
                    "yield_kg_ha": base + 40 * y + 300 * rain_z + rng.normal(0, 40),
                    "rain_anomaly_z": rain_z, "rain_first30_mm": 100 + 30 * rain_z,
                    "longest_dry_spell_days": 10 - 2 * rain_z,
                    "tmax_mean": 31 + rng.normal(), "enso_oni_mean": rng.normal(), "rain_total_mm": 500 + 80 * rain_z,
                    "rain_first60_mm": 200, "heavy_rain_days": 1, "heat_days": 0, "tmin_mean": 23.0,
                    "water_balance_mm": 0.0,
                }
            )  # fmt: skip
    return pd.DataFrame(rows)


def test_trend_target_uses_only_the_past() -> None:
    df = dataset.add_trend_target(_panel(2, 10)).sort_values(["location_id", "start_date"])
    g = df[df["location_id"] == "D0"].reset_index(drop=True)
    assert g["trend"].iloc[:5].isna().all() and g["trend"].iloc[5:].notna().all()
    changed = _panel(2, 10)
    changed.loc[(changed["location_id"] == "D0") & (changed["start_year"] == 2019), "yield_kg_ha"] = 99999.0
    g2 = dataset.add_trend_target(changed)
    # altering the LAST season's label must not change any earlier trend
    assert g2[(g2["location_id"] == "D0") & (g2["start_year"] < 2019)]["trend"].equals(
        df[(df["location_id"] == "D0") & (df["start_year"] < 2019)]["trend"]
    )


def test_estimated_labels_are_never_used() -> None:
    table = pd.DataFrame({"location_id": ["A"], "season_id": ["2020-YALA"]})
    stats = pd.DataFrame(
        {"district_id": ["A"], "season_id": ["2020-YALA"], "irrigation_type": ["all"], "yield_kg_ha": [4000.0],
         "is_estimated": [True], "coverage_note": [None]}
    )  # fmt: skip
    assert dataset.add_labels(table, stats).empty


def test_rolling_origin_never_trains_on_the_future() -> None:
    df = dataset.add_trend_target(_panel())
    df["is_shock"] = False
    res = evaluate.rolling_origin(df, n_test_seasons=3)
    assert res["start_date"].nunique() == 3
    assert {"b0", "b1", "cand_p10", "cand_p50", "cand_p90"} <= set(res.columns)
    assert (res["cand_p10"] <= res["cand_p50"]).all() and (res["cand_p50"] <= res["cand_p90"]).all()
    assert res.groupby("start_date")["n_train"].first().is_monotonic_increasing


def test_rolling_origin_refuses_tiny_data() -> None:
    df = dataset.add_trend_target(_panel(2, 8))
    df["is_shock"] = False
    with pytest.raises(ValueError, match="not enough training rows"):
        evaluate.rolling_origin(df, n_test_seasons=2)


def test_risk_level_thresholds() -> None:
    assert [evaluate.risk_level(p) for p in (0.05, 0.15, 0.29, 0.30, 0.8)] == [
        "low",
        "medium",
        "medium",
        "high",
        "high",
    ]


def _m(mae: float, cov: float | None = 0.8) -> Metrics:
    return Metrics(100, mae, 0.1, cov, None)


def test_gate_passes_only_when_everything_holds() -> None:
    assert registry.promotion_gate(_m(300), _m(400), _m(350)).passed
    g = registry.promotion_gate(_m(380), _m(400), _m(350))
    assert not g.passed and any("B1" in r for r in g.reasons)
    assert not registry.promotion_gate(_m(300, 0.5), _m(400), _m(350)).passed  # coverage too low
    assert not registry.promotion_gate(_m(300, None), _m(400), _m(350)).passed
    assert not registry.promotion_gate(_m(300), _m(400), _m(350), live=_m(280)).passed  # worse than live by > 2 %
    assert registry.promotion_gate(_m(285), _m(400), _m(350), live=_m(280)).passed
    assert not registry.promotion_gate(_m(300), _m(400), _m(350), validation_ok=False).passed
    assert not registry.promotion_gate(_m(300), _m(400), _m(350), max_psi=0.4).passed


def test_psi_detects_shift() -> None:
    rng = np.random.default_rng(0)
    a = rng.normal(0, 1, 2000)
    assert registry.psi(a, rng.normal(0, 1, 2000)) < 0.1
    assert registry.psi(a, rng.normal(2, 1, 2000)) > 0.25
