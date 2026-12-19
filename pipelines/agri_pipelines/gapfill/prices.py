"""Price gap-fill methods (docs/02 E1). Every filled value is flagged is_estimated + estimation_method.

Real (non-estimated) prices only feed seasonality and models; estimates are display-only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FFILL_MAX = 3  # missing weekdays -> ffill_price_short
INTERP_MAX = 10  # 4..10 -> interp_price_linear ; more than that stays missing
RATIO_WINDOW_DAYS = 90
RATIO_MAX_CV = 0.25
MAPE_LIMITS = {"interp_price_linear": 0.10, "ffill_price_short": 0.10, "market_ratio": 0.15}


def fill_daily(prices: pd.DataFrame) -> pd.DataFrame:
    """prices: columns date, price_rs_per_kg (one commodity x market x price type). Returns weekdays with flags."""
    df = prices[["date", "price_rs_per_kg"]].copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates("date").set_index("date").sort_index()
    idx = pd.bdate_range(df.index.min(), df.index.max())
    df = df.reindex(idx)
    df["is_estimated"] = False
    df["estimation_method"] = None
    missing = df["price_rs_per_kg"].isna()
    # run lengths of consecutive missing weekdays
    run_id = (missing != missing.shift()).cumsum()
    run_len = missing.groupby(run_id).transform("sum").where(missing, 0)
    ffilled = df["price_rs_per_kg"].ffill()
    interp = df["price_rs_per_kg"].interpolate(method="linear", limit_area="inside")
    short = missing & (run_len <= FFILL_MAX)
    mid = missing & (run_len > FFILL_MAX) & (run_len <= INTERP_MAX)
    df.loc[short, "price_rs_per_kg"] = ffilled[short]
    df.loc[mid, "price_rs_per_kg"] = interp[mid]
    df.loc[short, "is_estimated"] = True
    df.loc[short, "estimation_method"] = "ffill_price_short"
    df.loc[mid, "is_estimated"] = True
    df.loc[mid, "estimation_method"] = "interp_price_linear"
    out = df.reset_index().rename(columns={"index": "date"})
    out["date"] = out["date"].dt.date
    return out


def market_ratio_fill(target: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    """Fill target's missing days from reference x 90-day rolling median ratio, only if the ratio is stable (CV < 0.25).

    Both frames: columns date, price_rs_per_kg (real values). Returns only the NEW estimated rows.
    """
    t = target.assign(date=pd.to_datetime(target["date"])).set_index("date")["price_rs_per_kg"]
    r = reference.assign(date=pd.to_datetime(reference["date"])).set_index("date")["price_rs_per_kg"]
    both = pd.concat([t.rename("t"), r.rename("r")], axis=1, sort=True)
    ratio = (both["t"] / both["r"]).dropna()
    if len(ratio) < 20:
        return pd.DataFrame(columns=["date", "price_rs_per_kg", "is_estimated", "estimation_method"])
    med = ratio.rolling(f"{RATIO_WINDOW_DAYS}D").median()
    cv = ratio.rolling(f"{RATIO_WINDOW_DAYS}D").std() / ratio.rolling(f"{RATIO_WINDOW_DAYS}D").mean()
    med = med.reindex(both.index).ffill()
    cv = cv.reindex(both.index).ffill()
    need = both["t"].isna() & both["r"].notna() & med.notna() & (cv < RATIO_MAX_CV)
    out = pd.DataFrame(
        {"date": pd.DatetimeIndex(both.index[need]).date, "price_rs_per_kg": (both["r"] * med)[need].to_numpy()}
    )
    out["is_estimated"] = True
    out["estimation_method"] = "market_ratio"
    return out


def farmgate_estimate(wholesale: pd.DataFrame, factor: float) -> pd.DataFrame:
    """Estimated farm-gate price = wholesale x factor. Must be labelled 'estimated farm-gate price' in the UI."""
    if not 0 < factor <= 1:
        raise ValueError("farm-gate factor must be in (0, 1]")
    out = wholesale[["date"]].copy()
    out["price_rs_per_kg"] = wholesale["price_rs_per_kg"] * factor
    out["price_type"] = "producer"
    out["is_estimated"] = True
    out["estimation_method"] = "farmgate_discount"
    return out


def holdout_mape(series: pd.Series, method: str, *, n_holdout: int = 50, seed: int = 0) -> float:
    """Hide known single/short runs of values, refill with the method, return MAPE (docs/02 section I)."""
    rng = np.random.default_rng(seed)
    s = series.dropna()
    candidates = np.arange(5, len(s) - 15)
    picks = rng.choice(candidates, size=min(n_holdout, len(candidates)), replace=False)
    errs = []
    for i in picks:
        run = 1 if method == "ffill_price_short" else 6
        truth = s.iloc[i : i + run]
        masked = s.copy()
        masked.iloc[i : i + run] = np.nan
        frame = pd.DataFrame({"date": s.index, "price_rs_per_kg": masked.to_numpy()})
        filled = fill_daily(frame).set_index("date")["price_rs_per_kg"]
        got = filled.reindex(truth.index.date if hasattr(truth.index, "date") else truth.index)
        ok = got.notna().to_numpy()
        if ok.any():
            errs.append(np.mean(np.abs(got.to_numpy()[ok] - truth.to_numpy()[ok]) / truth.to_numpy()[ok]))
    if not errs:
        raise ValueError("no hold-out cases could be evaluated")
    return float(np.mean(errs))


def publishable(method: str, mape: float) -> bool:
    return mape < MAPE_LIMITS[method]
