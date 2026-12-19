"""L3 price seasonality (docs/05): descriptive monthly bands, no forecasting.

Only real (non-estimated) prices, deflated by CCPI to a base month. Needs >= min_years of data per month.
"""

from __future__ import annotations

import pandas as pd


def monthly_bands(
    prices: pd.DataFrame, ccpi: pd.Series, base_month: pd.Timestamp, *, last_years: int = 10, min_years: int = 5
) -> pd.DataFrame:
    """prices: columns date, price_rs_per_kg, is_estimated. ccpi: index = month start Timestamp.

    Returns rows month 1..12 with p10/p50/p90/n_years, omitting months with fewer than `min_years` years.
    """
    df = prices.loc[~prices["is_estimated"]].copy()
    if df.empty:
        return pd.DataFrame(columns=["month", "p10", "p50", "p90", "n_years"])
    df["date"] = pd.to_datetime(df["date"])
    df["ym"] = df["date"].dt.to_period("M").dt.to_timestamp()
    if ccpi.empty or base_month not in ccpi.index:
        raise ValueError("CCPI series must contain the base month")
    missing = set(df["ym"]) - set(ccpi.index)
    if missing:
        raise ValueError(f"CCPI missing for {len(missing)} price months; refusing to guess")
    df["real"] = df["price_rs_per_kg"] * ccpi.loc[base_month] / df["ym"].map(ccpi)
    cutoff = df["date"].max() - pd.DateOffset(years=last_years)
    df = df[df["date"] > cutoff]
    df["month"] = df["date"].dt.month
    df["year"] = df["date"].dt.year
    # one value per year-month first (median of the month), so heavily-sampled years don't dominate
    ym = df.groupby(["year", "month"], as_index=False)["real"].median()
    g = ym.groupby("month")["real"]
    out = pd.DataFrame(
        {"p10": g.quantile(0.10), "p50": g.quantile(0.50), "p90": g.quantile(0.90), "n_years": g.count()}
    )
    out = out[out["n_years"] >= min_years].reset_index()
    return out
