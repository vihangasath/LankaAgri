import numpy as np
import pandas as pd
import pytest
from agri_pipelines.gapfill import prices as g


def _series(n: int = 300, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2022-01-03", periods=n)
    return pd.DataFrame({"date": idx, "price_rs_per_kg": 100 + np.cumsum(rng.normal(0, 0.5, n))})


def _drop(df: pd.DataFrame, positions: list[int]) -> pd.DataFrame:
    return df.drop(df.index[positions]).reset_index(drop=True)


def test_short_gap_ffilled_and_flagged() -> None:
    df = _drop(_series(30), [10, 11])  # 2 missing weekdays
    out = g.fill_daily(df)
    est = out[out["is_estimated"]]
    assert len(est) == 2 and set(est["estimation_method"]) == {"ffill_price_short"}
    assert est["price_rs_per_kg"].nunique() == 1


def test_medium_gap_interpolated() -> None:
    df = _drop(_series(40), list(range(10, 16)))  # 6 missing
    est = g.fill_daily(df).query("is_estimated")
    assert len(est) == 6 and set(est["estimation_method"]) == {"interp_price_linear"}


def test_long_gap_left_missing() -> None:
    df = _drop(_series(60), list(range(10, 25)))  # 15 missing > 10
    out = g.fill_daily(df)
    assert out["price_rs_per_kg"].isna().sum() == 15 and not out["is_estimated"].any()


def test_real_values_never_flagged() -> None:
    out = g.fill_daily(_series(30))
    assert not out["is_estimated"].any() and out["estimation_method"].isna().all()


def test_market_ratio_only_when_stable() -> None:
    ref = _series(200, seed=2)
    tgt = ref.assign(price_rs_per_kg=ref["price_rs_per_kg"] * 1.1)
    tgt = _drop(tgt, [150])
    got = g.market_ratio_fill(tgt, ref)
    assert len(got) == 1 and got["estimation_method"].iloc[0] == "market_ratio"
    true = ref["price_rs_per_kg"].iloc[150] * 1.1
    assert abs(got["price_rs_per_kg"].iloc[0] - true) / true < 0.02
    noisy = ref.assign(price_rs_per_kg=ref["price_rs_per_kg"] * np.random.default_rng(3).uniform(0.3, 3.0, len(ref)))
    assert g.market_ratio_fill(_drop(noisy, [150]), ref).empty  # unstable ratio -> refuse


def test_farmgate_flagged_and_bounds() -> None:
    w = pd.DataFrame({"date": ["2024-01-01"], "price_rs_per_kg": [200.0]})
    out = g.farmgate_estimate(w, 0.7)
    assert out["price_rs_per_kg"].iloc[0] == pytest.approx(140.0) and out["is_estimated"].all()
    with pytest.raises(ValueError):
        g.farmgate_estimate(w, 1.3)


def test_holdout_mape_within_limits_on_smooth_series() -> None:
    s = _series(300).set_index("date")["price_rs_per_kg"]
    assert g.publishable("ffill_price_short", g.holdout_mape(s, "ffill_price_short"))
    assert g.publishable("interp_price_linear", g.holdout_mape(s, "interp_price_linear"))
