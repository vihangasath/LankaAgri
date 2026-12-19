"""NOAA CPC Oceanic Nino Index. Text table: SEAS YR TOTAL ANOM (3-month running seasons)."""

from __future__ import annotations

import pandas as pd

URL = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
_SEASONS = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]


def parse_oni(text: str) -> pd.DataFrame:
    """Return one row per 3-month season, dated at the centre month (DJF 1950 -> 1950-01-01)."""
    rows = []
    for line in text.splitlines()[1:]:
        parts = line.split()
        if len(parts) != 4 or parts[0] not in _SEASONS:
            continue
        seas, yr, total, anom = parts[0], int(parts[1]), float(parts[2]), float(parts[3])
        centre = _SEASONS.index(seas) + 1  # DJF centred on Jan
        rows.append(
            {
                "index_name": "oni",
                "month": pd.Timestamp(yr, centre, 1).date(),
                "season": seas,
                "value": anom,
                "total": total,
            }
        )
    if not rows:
        raise ValueError("no ONI rows parsed - format changed?")
    return pd.DataFrame(rows)
