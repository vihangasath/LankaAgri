"""Lanka Agri API (docs/06). Read-mostly; every numeric block carries as_of + sources."""

from __future__ import annotations

import os
from datetime import date
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from api import repo
from api.routers import data as data_router
from api.rules.weather_hints import hints
from api.services.forecast import get_forecast
from ml.rules.suitability import Requirements, SowingWindow, assess

app = FastAPI(title="Lanka Agri Advisor API", version="0.1.0")
app.include_router(data_router.router)
app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("AGRI_CORS_ORIGINS", "http://localhost:3000,http://localhost:3100").split(","),
    allow_methods=["GET"],
    allow_headers=["*"],
)

NOT_AVAILABLE = {"available": False, "message_code": "NO_DATA"}


@app.middleware("http")
async def cache_headers(request: Request, call_next: Any) -> Response:
    resp: Response = await call_next(request)
    if request.method == "GET" and resp.status_code == 200 and "cache-control" not in resp.headers:
        resp.headers["Cache-Control"] = "public, max-age=300"
    return resp


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/crops")
def list_crops() -> list[dict[str, Any]]:
    return [
        {
            "crop_id": c["crop_id"],
            "name_en": c["name_en"],
            "name_si": c["name_si"],
            "name_ta": c["name_ta"],
            "category": c["category"],
            "is_pilot": c["is_pilot"] == "true",
        }
        for c in repo.crops().values()
    ]


@app.get("/v1/locations/search")
def search_locations(q: str = Query(min_length=1, max_length=60)) -> list[dict[str, Any]]:
    """Substring search over district and DS-division names in si/ta/en (pg_trgm once the DB is live)."""
    ql = q.strip().lower()
    out: list[dict[str, Any]] = []
    for table, key in ((repo.districts(), "district_id"), (repo.locations(), "location_id")):
        for row in table.values():
            if any(ql in (row[k] or "").lower() for k in ("name_en", "name_si", "name_ta")):
                loc = repo.location(row[key])
                if loc:
                    out.append(loc)
    return out[:50]


@app.get("/v1/districts")
def list_districts() -> list[dict[str, Any]]:
    return [loc for d in repo.districts() if (loc := repo.location(d))]


@app.get("/v1/locations")
def list_locations(district_id: str | None = None) -> list[dict[str, Any]]:
    """DS divisions, optionally of one district."""
    return [
        loc
        for lid, row in repo.locations().items()
        if (district_id is None or row["district_id"] == district_id) and (loc := repo.location(lid))
    ]


def _loc_or_404(location_id: str) -> dict[str, Any]:
    loc = repo.location(location_id)
    if loc is None:
        raise HTTPException(404, "unknown location")
    return loc


@app.get("/v1/locations/{location_id}")
def get_location(location_id: str) -> dict[str, Any]:
    return _loc_or_404(location_id)


@app.get("/v1/weather/{location_id}/forecast")
async def forecast(location_id: str) -> dict[str, Any]:
    loc = _loc_or_404(location_id)
    if loc["lat"] is None or loc["lon"] is None:
        return {**NOT_AVAILABLE, "reason": "no coordinates for this location yet"}
    try:
        fc = await get_forecast(location_id, loc["lat"], loc["lon"])
    except httpx.HTTPError:
        raise HTTPException(503, "forecast provider unavailable") from None
    return {**fc, "available": True, "hints": hints(fc["days"])}


def _current_season_type(today: date) -> str:
    return "MAHA" if today.month >= 10 or today.month <= 3 else "YALA"


@app.get("/v1/locations/{location_id}/crops")
def location_crops(location_id: str, today: date | None = None) -> dict[str, Any]:
    """L1 suitability per crop. Sorted alphabetically within class - never by profit (rule 7)."""
    loc = _loc_or_404(location_id)
    today = today or date.today()
    stype = _current_season_type(today)
    results: list[dict[str, Any]] = []
    for c in repo.crops().values():
        base = next(
            (
                r
                for r in repo.suitability_rows()
                if r["crop_id"] == c["crop_id"] and r["season_type"] == stype and r["aez_code"] == loc["aez"]
            ),
            None,
        )
        rr = repo.requirement_rows().get(c["crop_id"])
        req = (
            Requirements(
                **{
                    k: float(rr[k]) if rr[k] else None
                    for k in ("t_opt_min", "t_opt_max", "t_abs_min", "t_abs_max", "rain_opt_min_mm", "rain_opt_max_mm")
                },
                drought_tolerance=rr["drought_tolerance"] or None,
            )
            if rr
            else None
        )
        cal = next(
            (r for r in repo.calendar_rows() if r["crop_id"] == c["crop_id"] and r["season_type"] == stype), None
        )
        window = (
            SowingWindow(
                int(cal["sow_start_doy"]),
                int(cal["sow_end_doy"]),
                int(cal["duration_days"]) if cal["duration_days"] else None,
            )
            if cal
            else None
        )
        s = assess(c["crop_id"], base["suitability"] if base else None, req, window, today)
        results.append(
            {
                "crop_id": c["crop_id"],
                "name_en": c["name_en"],
                "name_si": c["name_si"],
                "name_ta": c["name_ta"],
                "level": s.level,
                "reasons": s.reasons,
                "sowing_status": s.sowing_status,
                "duration_days": s.duration_days,
                "yield_range": None,
                "risk_level": None,
                "profit_range": None,  # models not live (Phase 3-4)
            }
        )
    order = {"recommended": 0, "possible": 1, "not_covered": 2, "not_recommended": 3}
    results.sort(key=lambda r: (order[r["level"]], r["name_en"]))
    return {
        "location": loc,
        "season_type": stype,
        "as_of": today.isoformat(),
        "crops": results,
        "message_code": "DISCLAIMER",
    }


@app.get("/v1/fertilizer")
def fertilizer(
    crop_id: str, location_id: str | None = None, irrigation: str | None = None, variety_age_class: str | None = None
) -> dict[str, Any]:
    """Verified DOA rows only. No match -> ASK_AI_OFFICER; a rate is never generated (rule 5)."""
    if crop_id not in repo.crops():
        raise HTTPException(404, "unknown crop")
    rows = [r for r in repo.fertilizer_rows() if r["crop_id"] == crop_id]
    if irrigation:
        rows = [r for r in rows if not r["irrigation_type"] or r["irrigation_type"] == irrigation]
    if variety_age_class:
        rows = [r for r in rows if not r["variety_age_class"] or r["variety_age_class"] == variety_age_class]
    if not rows:
        return {"available": False, "message_code": "ASK_AI_OFFICER"}
    return {
        "available": True,
        "rows": rows,
        "sources": sorted({r["source_url"] for r in rows}),
        "message_code": "DISCLAIMER",
    }


@app.get("/v1/locations/{location_id}/economics/{crop_id}")
def economics(location_id: str, crop_id: str) -> dict[str, Any]:
    _loc_or_404(location_id)
    if crop_id not in repo.crops():
        raise HTTPException(404, "unknown crop")
    return {**NOT_AVAILABLE, "reason": "cost-of-cultivation and price data not loaded yet"}


@app.get("/v1/prices/latest")
def latest_prices(location_id: str | None = None) -> dict[str, Any]:
    return {**NOT_AVAILABLE, "reason": "CBSL price pipeline not loaded yet"}
