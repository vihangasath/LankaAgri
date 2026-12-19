"""Nightly QA + aggregation (docs/09 section 4, 8). Published farmer-derived numbers need k >= 5 distinct reporters."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

K_MIN = 5
MAD_Z_LIMIT = 3.5
DEFAULT_RELIABILITY = 0.5


def robust_z(x: pd.Series) -> pd.Series:
    """Median/MAD z-score (0.6745 makes MAD comparable to a std). All-equal values give z = 0."""
    med = x.median()
    mad = (x - med).abs().median()
    if mad == 0 or np.isnan(mad):
        return pd.Series(0.0, index=x.index)
    z: pd.Series = 0.6745 * (x - med) / mad
    return z


def flag_outliers(df: pd.DataFrame, value_col: str, group_cols: list[str]) -> pd.Series:
    """True where |robust z| > 3.5 within crop x district x season. Groups < 5 rows are not flagged (no basis)."""
    out = pd.Series(False, index=df.index)
    for _, g in df.groupby(group_cols):
        if len(g) >= K_MIN:
            out.loc[g.index] = robust_z(g[value_col]).abs() > MAD_Z_LIMIT
    return out


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    order = np.argsort(values)
    v, w = values[order], weights[order]
    cum = np.cumsum(w)
    return float(v[np.searchsorted(cum, 0.5 * cum[-1])])


def aggregate(reports: pd.DataFrame, metric: str, value_col: str, level_col: str, level: str) -> pd.DataFrame:
    """reports: user_id, season_id, crop_id, <level_col>, <value_col>, reliability, status. Only k >= 5 returned.

    Flagged/rejected reports are excluded. One vote per user (their median) so a single prolific reporter
    cannot move a published number. p25/p75 are plain quantiles of the per-user values.
    """
    r = reports[(reports["status"] == "active") & reports[value_col].notna()]
    rows = []
    for (target, season, crop), g in r.groupby([level_col, "season_id", "crop_id"]):
        per_user = g.groupby("user_id").agg(v=(value_col, "median"), w=("reliability", "mean"))
        if len(per_user) < K_MIN:
            continue
        rows.append(
            {
                "level": level, "target_id": target, "season_id": season, "crop_id": crop, "metric": metric,
                "n_reporters": len(per_user),
                "p50": weighted_median(per_user["v"].to_numpy(), per_user["w"].to_numpy()),
                "p25": float(per_user["v"].quantile(0.25)), "p75": float(per_user["v"].quantile(0.75)),
            }
        )  # fmt: skip
    return pd.DataFrame(rows)


def run_nightly(conn: Any) -> dict[str, int]:
    """Flag outliers, then rebuild app.report_aggregates (district level) from active reports."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT r.report_id::text, r.user_id::text, r.season_id, r.crop_id, l.district_id, r.status, "
            "r.sale_price_rs_per_kg, "
            "CASE WHEN r.area_acres > 0 THEN r.quantity_kg / r.area_acres END AS yield_kg_acre "
            "FROM app.farmer_reports r JOIN app.farms f USING (farm_id) "
            "JOIN geo.locations l ON l.location_id = f.location_id "
            "JOIN app.consents c ON c.user_id = r.user_id AND c.purpose = 'aggregate_research' "
            "AND c.granted AND c.withdrawn_at IS NULL"
        )
        cols = [d.name for d in cur.description or []]
        df = pd.DataFrame(cur.fetchall(), columns=cols)
    flagged = 0
    if not df.empty:
        df["reliability"] = DEFAULT_RELIABILITY
        for col in ("sale_price_rs_per_kg", "yield_kg_acre"):
            df[col] = df[col].astype(float)
            mask = flag_outliers(df, col, ["crop_id", "district_id", "season_id"]) & (df["status"] == "active")
            if mask.any():
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE app.farmer_reports SET status = 'flagged', "
                        "quality_flags = array_append(quality_flags, %s) WHERE report_id = ANY(%s::uuid[])",
                        (f"outlier_{col}", list(df.loc[mask, "report_id"])),
                    )
                df.loc[mask, "status"] = "flagged"
                flagged += int(mask.sum())
    parts = []
    if not df.empty:
        parts.append(aggregate(df, "yield_kg_acre", "yield_kg_acre", "district_id", "district"))
        parts.append(aggregate(df, "price_rs_kg", "sale_price_rs_per_kg", "district_id", "district"))
    agg = (
        pd.concat([p for p in parts if not p.empty], ignore_index=True)
        if any(not p.empty for p in parts)
        else pd.DataFrame()
    )
    with conn.cursor() as cur:
        cur.execute("DELETE FROM app.report_aggregates")  # rebuilt each night: rows that fell below k disappear
        for rec in agg.to_dict("records"):
            cur.execute(
                "INSERT INTO app.report_aggregates (level, target_id, season_id, crop_id, metric, n_reporters, "
                "p25, p50, p75, computed_at) VALUES (%(level)s, %(target_id)s, %(season_id)s, %(crop_id)s, "
                "%(metric)s, %(n_reporters)s, %(p25)s, %(p50)s, %(p75)s, now())",
                rec,
            )
    return {"reports_considered": len(df), "newly_flagged": flagged, "aggregates_published": len(agg)}
