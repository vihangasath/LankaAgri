"""Paths and shared settings."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("AGRI_ROOT", Path(__file__).resolve().parents[2]))
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
REFERENCE = ROOT / "reference"

# Sri Lanka bounding box (lon_min, lat_min, lon_max, lat_max)
SL_BBOX = (79.4, 5.8, 82.0, 10.0)

MIN_REQUEST_GAP_S = 2.0  # CLAUDE.md rule 19


def user_agent() -> str:
    """Identify ourselves politely; contact email comes from the environment."""
    return os.environ.get("AGRI_USER_AGENT", "lanka-agri/0.1 (contact: not-configured)")
