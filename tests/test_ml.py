from datetime import date

import pandas as pd
import pytest

from ml.economics.simulate import Quantiles, crowding_ratio, simulate
from ml.prices.seasonality import monthly_bands
from ml.rules.suitability import Requirements, SowingWindow, assess, sowing_status
from ml.yield_risk.baseline import historical_range, rolling_origin_b0, trend_forecast


def test_not_covered_when_no_reference() -> None:
    s = assess("paddy", None, None, None, date(2026, 12, 19))
    assert s.level == "not_covered" and s.reasons == ["NOT_COVERED"]


def test_downgrade_and_reasons() -> None:
    req = Requirements(rain_opt_min_mm=400, rain_opt_max_mm=900, drought_tolerance="low")
    s = assess("beans", "recommended", req, None, date(2026, 12, 19), season_rain_mm=300, outlook_p_below=0.5)
    assert s.level == "possible"
    assert "RAIN_BELOW_OPT" in s.reasons and "OUTLOOK_BELOW_NORMAL_RAIN" in s.reasons


def test_outside_absolute_temp_is_not_recommended() -> None:
    req = Requirements(t_opt_min=20, t_opt_max=28, t_abs_min=10, t_abs_max=35)
    s = assess("x", "recommended", req, None, date(2026, 1, 1), season_mean_temp_c=38)
    assert s.level == "not_recommended"


def test_sowing_window_wraps_year() -> None:
    w = SowingWindow(start_doy=274, end_doy=15)  # ~Oct 1 -> Jan 15
    assert sowing_status(w, date(2026, 12, 19)) == "open"
    assert sowing_status(w, date(2026, 6, 1)) == "upcoming"


def test_sowing_window_closed() -> None:
    assert sowing_status(SowingWindow(100, 150), date(2026, 12, 19)) == "closed"


def test_simulation_ranges_ordered_and_breakeven() -> None:
    e = simulate(200_000, Quantiles(1500, 2000, 2600), Quantiles(80, 100, 130))
    assert e.revenue.p10 < e.revenue.p50 < e.revenue.p90
    assert e.profit.p10 < e.profit.p50 < e.profit.p90
    assert e.breakeven_yield_kg_acre == pytest.approx(2000.0)
    assert 0 <= e.p_loss <= 1


def test_simulation_rejects_bad_quantiles() -> None:
    with pytest.raises(ValueError):
        simulate(1000, Quantiles(5, 3, 9), Quantiles(1, 2, 3))


def test_crowding() -> None:
    assert crowding_ratio(1200, 1000) == (1.2, True)
    assert crowding_ratio(1000, 1000)[1] is False


def test_trend_has_no_lookahead_and_needs_history() -> None:
    s = pd.Series([1.0, 2, 3, 4, 5, 6], index=list("abcdef"))
    assert trend_forecast(s.iloc[:5]) == pytest.approx(6.0)
    with pytest.raises(ValueError):
        trend_forecast(s.iloc[:3])


def test_b0_rolling_origin() -> None:
    s = pd.Series(range(1, 21), index=[f"s{i}" for i in range(20)], dtype=float)
    res = rolling_origin_b0(s, n_test=5)
    assert len(res) == 5 and res["abs_err"].max() < 1e-9


def test_historical_range_requires_enough_data() -> None:
    assert historical_range(pd.Series([1.0, 2, 3])) is None
    assert historical_range(pd.Series(range(1, 21), dtype=float)) is not None


def test_seasonality_refuses_missing_ccpi() -> None:
    dates = pd.date_range("2018-01-01", "2024-12-31", freq="15D")
    prices = pd.DataFrame({"date": dates, "price_rs_per_kg": 100.0, "is_estimated": False})
    months = pd.date_range("2018-01-01", "2024-11-01", freq="MS")  # Dec 2024 missing
    ccpi = pd.Series(100.0, index=months)
    with pytest.raises(ValueError):
        monthly_bands(prices, ccpi, pd.Timestamp("2024-11-01"))


def test_seasonality_deflates_and_bands() -> None:
    dates = pd.date_range("2016-01-01", "2024-12-31", freq="10D")
    prices = pd.DataFrame({"date": dates, "price_rs_per_kg": 100.0, "is_estimated": False})
    months = pd.date_range("2016-01-01", "2024-12-01", freq="MS")
    ccpi = pd.Series(100.0, index=months)
    out = monthly_bands(prices, ccpi, pd.Timestamp("2024-12-01"))
    assert len(out) == 12 and (out["p50"] == 100.0).all() and (out["n_years"] >= 5).all()
