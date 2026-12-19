"""Training table for the yield/risk model (docs/05 L2): season features x official yield labels x trend anomaly.

Labels are real DCS yields only (never estimated). Trend per district x season type uses ONLY earlier seasons.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from agri_pipelines import seasons as seas

from ml.features import season_features as sf
from ml.yield_risk.baseline import trend_forecast

MIN_HISTORY = 5

CORE_FEATURES = ["rain_anomaly_z", "rain_first30_mm", "longest_dry_spell_days", "tmax_mean", "enso_oni_mean"]
ALL_FEATURES = [
    "rain_total_mm", "rain_first30_mm", "rain_first60_mm", "longest_dry_spell_days", "heavy_rain_days",
    "heat_days", "tmax_mean", "tmin_mean", "water_balance_mm", "rain_anomaly_z", "enso_oni_mean", "prev_anomaly",
]  # fmt: skip


def weather_season_table(weather_dir: Path, oni: pd.DataFrame) -> pd.DataFrame:
    """One row per location x completed season (features NaN when >5 % of days are missing)."""
    rows = []
    for f in sorted(weather_dir.glob("*.parquet")):
        w = pd.read_parquet(f)
        loc = str(w["location_id"].iloc[0])
        daily = w.assign(date=pd.to_datetime(w["date"])).set_index("date")[["rain_mm", "tmax_c", "tmin_c", "et0_mm"]]
        first, last = daily.index.min().date(), daily.index.max().date()
        for s in seas.all_seasons(first.year, last.year):
            if s.start_date < first or s.end_date > last:
                continue  # only seasons fully inside the downloaded window
            feats = sf.season_features(daily, s.start_date, s.end_date)
            feats.update(
                location_id=loc, season_id=s.season_id, season_type=s.season_type, start_year=s.start_date.year,
                start_date=s.start_date, enso_oni_mean=sf.oni_season_mean(oni, s.start_date, s.end_date),
            )  # fmt: skip
            rows.append(feats)
    df = pd.DataFrame(rows)
    return sf.add_anomalies(df) if len(df) else df


def add_labels(
    table: pd.DataFrame, crop_stats: pd.DataFrame, irrigation: str = "all", *, exclude_flagged: bool = False
) -> pd.DataFrame:
    lab = crop_stats[(crop_stats["irrigation_type"] == irrigation) & crop_stats["yield_kg_ha"].notna()]
    lab = lab[~lab["is_estimated"].astype(bool)]  # rule 3: never train on estimated labels
    if exclude_flagged:
        lab = lab[lab["coverage_note"].isna()]
    lab = lab[["district_id", "season_id", "yield_kg_ha", "coverage_note"]].rename(
        columns={"district_id": "location_id"}
    )
    return table.merge(lab, on=["location_id", "season_id"], how="inner")


def add_trend_target(df: pd.DataFrame, window: int = 15) -> pd.DataFrame:
    """trend (earlier same-type seasons only), anomaly = yield/trend - 1, prev_anomaly (previous season)."""
    out = df.sort_values(["location_id", "start_date"]).copy()
    out["trend"] = np.nan
    for (_, _), g in out.groupby(["location_id", "season_type"]):
        ys = g["yield_kg_ha"].to_numpy(dtype=float)
        for k, idx in enumerate(g.index):
            if k >= MIN_HISTORY:
                out.loc[idx, "trend"] = trend_forecast(pd.Series(ys[:k]), window)
    out["anomaly"] = out["yield_kg_ha"] / out["trend"] - 1
    out["prev_anomaly"] = out.groupby("location_id")["anomaly"].shift(1)
    return out


def apply_shocks(df: pd.DataFrame, shocks_csv: Path) -> pd.DataFrame:
    shocks = set(pd.read_csv(shocks_csv)["season_id"])
    out = df.copy()
    out["is_shock"] = out["season_id"].isin(shocks)
    return out
