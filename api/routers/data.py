"""Crop detail with district history, weather history/progress, community prices (k >= 5 only)."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

import numpy as np
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query

from api import repo
from api.db import get_conn
from api.services import weather_store

router = APIRouter()
HISTORY_WINDOW = 15


def district_yield_history(conn: psycopg.Connection[Any], district_id: str, crop_id: str) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT season_id, yield_kg_ha, sown_ha, production_t, coverage_note, "
            "source_url "
            "FROM agri.crop_stats c JOIN ref.seasons s USING (season_id) "
            "WHERE district_id = %s AND crop_id = %s AND irrigation_type = 'all' AND NOT is_estimated "
            "AND yield_kg_ha IS NOT NULL ORDER BY s.start_date",
            (district_id, crop_id),
        )
        return [
            {
                "season_id": r[0],
                "yield_kg_ha": float(r[1]),
                "sown_ha": None if r[2] is None else float(r[2]),
                "production_t": None if r[3] is None else float(r[3]),
                "coverage_note": r[4],
                "source_url": r[5],
            }
            for r in cur.fetchall()
        ]


def historical_range(history: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Typical yield range of recent comparable seasons - descriptive, NOT a forecast (docs/05 fallback)."""
    comparable = [h["yield_kg_ha"] for h in history if h["coverage_note"] is None][-HISTORY_WINDOW:]
    if len(comparable) < 8:
        return None
    p10, p50, p90 = (float(x) for x in np.percentile(comparable, [10, 50, 90]))
    return {"p10": round(p10), "p50": round(p50), "p90": round(p90), "n_seasons": len(comparable), "unit": "kg/ha",
            "basis": "district_history", "is_forecast": False}  # fmt: skip


@router.get("/v1/locations/{location_id}/crops/{crop_id}")
def crop_detail(location_id: str, crop_id: str, conn: psycopg.Connection[Any] = Depends(get_conn)) -> dict[str, Any]:
    loc = repo.location(location_id)
    if loc is None or crop_id not in repo.crops():
        raise HTTPException(404, "unknown location or crop")
    history = district_yield_history(conn, loc["district_id"], crop_id)
    with conn.cursor() as cur:
        cur.execute("SELECT season_id FROM ref.seasons WHERE season_id = ANY(%s)", ([h["season_id"] for h in history],))
    shocks = {
        "2021-22-MAHA": "fertilizer_import_ban"
    }  # reference/shocks.csv; shown so a low season is not mistaken for weather
    for h in history:
        h["shock"] = shocks.get(h["season_id"])
    return {
        "location": loc,
        "crop_id": crop_id,
        "district_history": history,
        "yield_range": historical_range(history),
        "message_code": "DISCLAIMER" if history else "NO_DATA",
        "note_code": "DISTRICT_AVERAGE_NOT_YOUR_FARM",
    }


@router.get("/v1/weather/{location_id}/history")
def weather_history(
    location_id: str,
    date_from: date = Query(alias="from"),
    date_to: date = Query(alias="to"),
    agg: Literal["month"] = "month",
) -> dict[str, Any]:
    if repo.location(location_id) is None:
        raise HTTPException(404, "unknown location")
    if date_to < date_from or (date_to - date_from).days > 366 * 40:
        raise HTTPException(422, "invalid date range")
    w = weather_store.load(location_id)
    if w is None:
        return {"available": False, "message_code": "NO_DATA"}
    return {
        "available": True,
        "agg": agg,
        "months": weather_store.monthly(w, date_from, date_to),
        "as_of": w.index.max().date().isoformat(),
        "source": {"source_id": "openmeteo_archive", "is_estimated": False},
    }


@router.get("/v1/weather/{location_id}/season-progress")
def season_progress(location_id: str, today: date | None = None) -> dict[str, Any]:
    if repo.location(location_id) is None:
        raise HTTPException(404, "unknown location")
    w = weather_store.load(location_id)
    if w is None:
        return {"available": False, "message_code": "NO_DATA"}
    return weather_store.season_progress(w, today or date.today())


@router.get("/v1/community/{location_id}/prices")
def community_prices(
    location_id: str, crop_id: str, conn: psycopg.Connection[Any] = Depends(get_conn)
) -> dict[str, Any]:
    """Farmer-reported prices, district level, only where >= 5 distinct reporters (enforced by the DB too)."""
    loc = repo.location(location_id)
    if loc is None:
        raise HTTPException(404, "unknown location")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT season_id, n_reporters, p25, p50, p75, computed_at FROM app.report_aggregates "
            "WHERE level = 'district' AND target_id = %s AND crop_id = %s AND metric = 'price_rs_kg' "
            "AND n_reporters >= 5 "
            "ORDER BY season_id DESC",
            (loc["district_id"], crop_id),
        )
        rows = cur.fetchall()
    if not rows:
        return {"available": False, "message_code": "NO_DATA"}
    return {
        "available": True, "level": "district", "label_code": "FARMER_REPORTED_NOT_OFFICIAL",
        "rows": [{"season_id": r[0], "n_reporters": r[1], "p25": float(r[2]), "p50": float(r[3]), "p75": float(r[4]),
                  "as_of": r[5].date().isoformat()} for r in rows],
    }  # fmt: skip
