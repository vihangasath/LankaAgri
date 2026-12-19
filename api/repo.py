"""Read-only data access. Reads reference CSVs now; swaps to Postgres once the DB is loaded."""

from __future__ import annotations

import csv
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

REFERENCE = Path(os.environ.get("AGRI_REFERENCE", Path(__file__).resolve().parents[1] / "reference"))


def _rows(name: str) -> list[dict[str, str]]:
    path = REFERENCE / name
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(ln for ln in f if not ln.startswith("#")))


@lru_cache
def districts() -> dict[str, dict[str, str]]:
    return {r["district_id"]: r for r in _rows("districts.csv")}


@lru_cache
def crops() -> dict[str, dict[str, str]]:
    return {r["crop_id"]: r for r in _rows("crops.csv")}


@lru_cache
def fertilizer_rows() -> list[dict[str, str]]:
    """Only rows with verified_by set are ever returned (CLAUDE.md rule 5)."""
    return [r for r in _rows("fertilizer_recommendations.csv") if r.get("verified_by", "").strip()]


@lru_cache
def suitability_rows() -> list[dict[str, str]]:
    return [r for r in _rows("crop_suitability.csv") if r.get("verified_by", "").strip()]


@lru_cache
def requirement_rows() -> dict[str, dict[str, str]]:
    return {r["crop_id"]: r for r in _rows("crop_requirements.csv") if r.get("verified_by", "").strip()}


@lru_cache
def calendar_rows() -> list[dict[str, str]]:
    return [r for r in _rows("crop_calendar.csv") if r.get("verified_by", "").strip()]


def clear_caches() -> None:
    for fn in (districts, locations, crops, fertilizer_rows, suitability_rows, requirement_rows, calendar_rows):
        fn.cache_clear()


@lru_cache
def locations() -> dict[str, dict[str, str]]:
    return {r["location_id"]: r for r in _rows("locations.csv")}


def _num(v: str) -> float | None:
    return float(v) if v not in ("", None) else None


def location(location_id: str) -> dict[str, Any] | None:
    """A DS division (preferred) or a district. Coordinates are representative points inside the polygon."""
    ds = locations().get(location_id)
    if ds is not None:
        d = districts().get(ds["district_id"], {})
        return {
            "location_id": ds["location_id"],
            "level": "ds",
            "name_en": ds["name_en"],
            "name_si": ds["name_si"] or None,
            "name_ta": ds["name_ta"] or None,
            "district_id": ds["district_id"],
            "district_name_en": d.get("name_en"),
            "lat": _num(ds["lat"]),
            "lon": _num(ds["lon"]),
            "is_pilot": ds["is_pilot"] == "true",
            "aez": None,  # no verified AEZ yet -> shown as "not available"
        }
    dist = districts().get(location_id)
    if dist is None:
        return None
    d = dist
    return {
        "location_id": d["district_id"],
        "level": "district",
        "name_en": d["name_en"],
        "name_si": d["name_si"] or None,
        "name_ta": d["name_ta"] or None,
        "district_id": d["district_id"],
        "district_name_en": d["name_en"],
        "lat": _num(d["lat"]),
        "lon": _num(d["lon"]),
        "is_pilot": d["is_pilot"] == "true",
        "aez": None,
    }
