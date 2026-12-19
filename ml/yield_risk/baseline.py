"""Yield anomaly vs trend + baseline B0 and rolling-origin evaluation skeleton (docs/05 L2).

Trend is fitted ONLY on seasons before the target (no look-ahead). Labels must be real, non-estimated yields.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def trend_forecast(history: pd.Series, window: int = 15) -> float:
    """Linear trend over the last `window` observations, extrapolated one step. Needs >= 5 points."""
    h = history.dropna().tail(window)
    if len(h) < 5:
        raise ValueError("need at least 5 past seasons to fit a trend")
    x = np.arange(len(h))
    slope, intercept = np.polyfit(x, h.to_numpy(dtype=float), 1)
    return float(intercept + slope * len(h))


def rolling_origin_b0(series: pd.Series, n_test: int = 10, window: int = 15) -> pd.DataFrame:
    """Baseline B0: yield = trend (anomaly 0). Returns actual, predicted, abs error per test season."""
    rows = []
    for i in range(len(series) - n_test, len(series)):
        past = series.iloc[:i]
        if past.dropna().shape[0] < 5 or pd.isna(series.iloc[i]):
            continue
        pred = trend_forecast(past, window)
        rows.append(
            {"season": series.index[i], "actual": series.iloc[i], "pred": pred, "abs_err": abs(series.iloc[i] - pred)}
        )
    return pd.DataFrame(rows)


def historical_range(history: pd.Series, window: int = 15) -> tuple[float, float, float] | None:
    """Fallback shown when no model passes the gate: trend-adjusted p10/p50/p90 of past yields."""
    h = history.dropna().tail(window)
    if len(h) < 8:
        return None
    a = np.percentile(h.to_numpy(dtype=float), [10, 50, 90])
    return float(a[0]), float(a[1]), float(a[2])
