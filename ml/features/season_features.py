"""Season features per location (docs/02 A5, docs/04 wx.season_features). Computed, never estimated.

A season with more than MAX_MISSING_FRAC missing days yields NaN features rather than a guess.
Thresholds (also in docs/DECISIONS.md): dry day < 1 mm, heavy rain >= 50 mm, heat day Tmax >= 35 C,
onset = first wet day (>= 1 mm) of the first 5-day window with >= 25 mm that is not followed by a 10-day dry spell
within the next 30 days.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

DRY_MM = 1.0
HEAVY_MM = 50.0
HEAT_C = 35.0
ONSET_WINDOW_DAYS = 5
ONSET_MM = 25.0
ONSET_FOLLOW_DAYS = 30
ONSET_DRY_SPELL = 10
MAX_MISSING_FRAC = 0.05

FEATURE_COLS = [
    "rain_total_mm",
    "rain_first30_mm",
    "rain_first60_mm",
    "onset_date",
    "longest_dry_spell_days",
    "heavy_rain_days",
    "heat_days",
    "tmax_mean",
    "tmin_mean",
    "et0_total_mm",
    "water_balance_mm",
]


def longest_run(mask: np.ndarray) -> int:
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def onset_date(daily: pd.DataFrame) -> date | None:
    """daily: indexed by consecutive dates, with rain_mm. Returns None if no onset in the window."""
    rain = daily["rain_mm"].to_numpy(dtype=float)
    n = len(rain)
    for i in range(0, n - ONSET_WINDOW_DAYS + 1):
        w = rain[i : i + ONSET_WINDOW_DAYS]
        if np.isnan(w).any() or w.sum() < ONSET_MM:
            continue
        follow = rain[i + ONSET_WINDOW_DAYS : i + ONSET_WINDOW_DAYS + ONSET_FOLLOW_DAYS]
        if len(follow) < ONSET_FOLLOW_DAYS:
            return None  # cannot confirm - do not guess
        if longest_run(follow < DRY_MM) < ONSET_DRY_SPELL:
            first_wet = i + int(np.argmax(w >= DRY_MM))  # onset = first wet day inside the qualifying window
            onset: date = pd.Timestamp(daily.index[first_wet]).date()
            return onset
    return None


def season_features(daily: pd.DataFrame, start: date, end: date) -> dict[str, object]:
    """daily: DatetimeIndex, columns rain_mm, tmax_c, tmin_c, et0_mm."""
    idx = pd.date_range(start, end, freq="D")
    d = daily.reindex(idx)
    out: dict[str, object] = {c: np.nan for c in FEATURE_COLS}
    out["onset_date"] = None
    out["n_days"] = len(idx)
    out["n_missing"] = int(d["rain_mm"].isna().sum())
    if out["n_missing"] > MAX_MISSING_FRAC * len(idx):  # type: ignore[operator]
        out["complete"] = False
        return out
    out["complete"] = True
    rain = d["rain_mm"]
    out["rain_total_mm"] = float(rain.sum())
    out["rain_first30_mm"] = float(rain.iloc[:30].sum())
    out["rain_first60_mm"] = float(rain.iloc[:60].sum())
    out["onset_date"] = onset_date(d)
    out["longest_dry_spell_days"] = longest_run((rain < DRY_MM).to_numpy())
    out["heavy_rain_days"] = int((rain >= HEAVY_MM).sum())
    out["heat_days"] = int((d["tmax_c"] >= HEAT_C).sum())
    out["tmax_mean"] = float(d["tmax_c"].mean())
    out["tmin_mean"] = float(d["tmin_c"].mean())
    out["et0_total_mm"] = float(d["et0_mm"].sum()) if d["et0_mm"].notna().any() else np.nan
    out["water_balance_mm"] = out["rain_total_mm"] - out["et0_total_mm"]  # type: ignore[operator]
    return out


def add_anomalies(features: pd.DataFrame, base_first: int = 1991, base_last: int = 2020) -> pd.DataFrame:
    """Rain anomaly vs the 1991-2020 mean of the same season type (needs season_type + start_year columns)."""
    f = features.copy()
    base = f[(f["start_year"] >= base_first) & (f["start_year"] <= base_last) & f["rain_total_mm"].notna()]
    stats = base.groupby("season_type")["rain_total_mm"].agg(["mean", "std"])
    f["rain_anomaly_pct"] = np.nan
    f["rain_anomaly_z"] = np.nan
    for stype, row in stats.iterrows():
        m = f["season_type"] == stype
        if row["mean"] > 0:
            f.loc[m, "rain_anomaly_pct"] = (f.loc[m, "rain_total_mm"] / row["mean"] - 1) * 100
        if row["std"] and row["std"] > 0:
            f.loc[m, "rain_anomaly_z"] = (f.loc[m, "rain_total_mm"] - row["mean"]) / row["std"]
    return f


def oni_season_mean(oni: pd.DataFrame, start: date, end: date) -> float:
    """Mean ONI anomaly over the months of a season; NaN if any month is missing."""
    months = pd.period_range(start, end, freq="M")
    s = oni.assign(p=pd.to_datetime(oni["month"]).dt.to_period("M")).set_index("p")["value"]
    vals = [s.get(m, np.nan) for m in months]
    return float(np.mean(vals)) if not np.isnan(vals).any() else float("nan")
