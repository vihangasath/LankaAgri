"""Farming hints from a forecast. Simple, transparent thresholds; hints are codes translated by the client.

Fertilizer-related hints are cautionary only; actual rates come exclusively from verified DOA rows.
"""

from __future__ import annotations

from typing import Any

HEAVY_RAIN_MM = 50.0
RAIN_DELAY_MM = 25.0
HEAT_C = 35.0
HIGH_WIND_MS = 12.0


def hints(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """days: [{date, rain_mm, rain_prob_pct, tmax_c, wind_max_ms}, ...] (next days, in order)."""
    out: list[dict[str, Any]] = []
    for i, d in enumerate(days):
        rain = d.get("rain_mm")
        if rain is not None and rain >= HEAVY_RAIN_MM:
            out.append({"code": "HEAVY_RAIN", "date": d["date"], "value": rain})
        elif rain is not None and rain >= RAIN_DELAY_MM and i < 3:
            out.append({"code": "RAIN_DELAY_FERTILIZER", "date": d["date"], "value": rain})
        if d.get("tmax_c") is not None and d["tmax_c"] >= HEAT_C:
            out.append({"code": "HEAT", "date": d["date"], "value": d["tmax_c"]})
        if d.get("wind_max_ms") is not None and d["wind_max_ms"] >= HIGH_WIND_MS:
            out.append({"code": "HIGH_WIND", "date": d["date"], "value": d["wind_max_ms"]})
    return out
