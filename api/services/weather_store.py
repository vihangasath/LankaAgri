"""Read downloaded weather history (Parquet; docs/03 section 7: full history stays in Parquet, not Postgres)."""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

import pandas as pd
from agri_pipelines import config
from agri_pipelines.seasons import Season, maha, yala

DIRS = ("weather_daily", "weather_daily_district")
BASELINE = (1991, 2020)


@lru_cache(maxsize=64)
def _load(location_id: str, mtime: float) -> pd.DataFrame | None:  # mtime keys the cache so new downloads are seen
    for d in DIRS:
        f = config.PROCESSED / d / f"{location_id}.parquet"
        if f.exists():
            w = pd.read_parquet(f)
            return w.assign(date=pd.to_datetime(w["date"])).set_index("date").sort_index()
    return None


def load(location_id: str) -> pd.DataFrame | None:
    for d in DIRS:
        f = config.PROCESSED / d / f"{location_id}.parquet"
        if f.exists():
            return _load(location_id, f.stat().st_mtime)
    return None


def monthly(w: pd.DataFrame, start: date, end: date) -> list[dict[str, object]]:
    sel = w.loc[str(start) : str(end)]
    g = sel.resample("MS").agg({"rain_mm": "sum", "tmax_c": "mean", "tmin_c": "mean"})
    days = sel["rain_mm"].resample("MS").count().astype(int).tolist()
    out: list[dict[str, object]] = []
    for ts, rain, tmax, tmin, n in zip(g.index, g["rain_mm"], g["tmax_c"], g["tmin_c"], days, strict=True):
        out.append(
            {
                "month": ts.strftime("%Y-%m"),
                "rain_mm": None if n == 0 else round(float(rain), 1),
                "tmax_c": None if pd.isna(tmax) else round(float(tmax), 1),
                "tmin_c": None if pd.isna(tmin) else round(float(tmin), 1),
                "days": n,
            }
        )
    return out


def current_season(today: date) -> Season:
    return maha(today.year) if today.month >= 10 else maha(today.year - 1) if today.month <= 3 else yala(today.year)


def season_progress(w: pd.DataFrame, today: date) -> dict[str, object]:
    """Rain so far vs the 1991-2020 mean for the same calendar window; dry spell and onset so far."""
    s = current_season(today)
    last = min(w.index.max().date(), today)
    if last < s.start_date:
        return {"available": False, "message_code": "NO_DATA"}
    so_far = w.loc[str(s.start_date) : str(last), "rain_mm"]
    days = (last - s.start_date).days + 1
    normals = []
    for y in range(BASELINE[0], BASELINE[1] + 1):
        start = date(y, s.start_date.month, s.start_date.day)
        end = start + timedelta(days=days - 1)
        win = w.loc[str(start) : str(end), "rain_mm"]
        if len(win) == days and win.notna().all():
            normals.append(float(win.sum()))
    if len(so_far) < days * 0.95 or len(normals) < 20:
        return {"available": False, "message_code": "NO_DATA"}
    normal = sum(normals) / len(normals)
    dry = 0
    for v in so_far.to_numpy()[::-1]:  # current dry spell = trailing run of days < 1 mm
        if v < 1.0:
            dry += 1
        else:
            break
    return {
        "available": True,
        "season_id": s.season_id,
        "as_of": last.isoformat(),
        "days_elapsed": days,
        "rain_so_far_mm": round(float(so_far.sum()), 1),
        "normal_so_far_mm": round(normal, 1),
        "pct_of_normal": round(100 * float(so_far.sum()) / normal, 0) if normal > 0 else None,
        "current_dry_spell_days": dry,
        "baseline": f"{BASELINE[0]}-{BASELINE[1]} mean, n={len(normals)} years",
        "source": {"source_id": "openmeteo_archive", "is_estimated": False},
    }
