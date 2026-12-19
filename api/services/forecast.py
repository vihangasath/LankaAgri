"""Open-Meteo forecast with a 1-hour in-process cache per location. Coordinates are never logged."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

import httpx
from agri_pipelines import config
from agri_pipelines.sources import openmeteo

TTL_S = 3600
_cache: dict[str, tuple[float, dict[str, Any]]] = {}


async def get_forecast(
    location_id: str, lat: float, lon: float, client: httpx.AsyncClient | None = None
) -> dict[str, Any]:
    hit = _cache.get(location_id)
    if hit and time.monotonic() - hit[0] < TTL_S:
        return hit[1]
    params: dict[str, str | int | float] = {
        "latitude": lat,
        "longitude": lon,
        "daily": openmeteo.FORECAST_DAILY,
        "forecast_days": 7,
        "timezone": "Asia/Colombo",
        "wind_speed_unit": "ms",
    }
    own = client is None
    http = client or httpx.AsyncClient(headers={"User-Agent": config.user_agent()}, timeout=15)
    try:
        r = await http.get(openmeteo.FORECAST_URL, params=params)
        r.raise_for_status()
        payload = r.json()
    finally:
        if own:
            await http.aclose()
    df = openmeteo.parse_forecast(payload)
    days = [
        {k: (None if v != v else v) for k, v in row.items()} | {"date": row["date"].isoformat()}
        for row in df.to_dict("records")
    ]
    result = {
        "days": days,
        "as_of": datetime.now(UTC).isoformat(),
        "source": {"source_id": "openmeteo_forecast", "url": openmeteo.FORECAST_URL, "is_estimated": False},
    }
    _cache[location_id] = (time.monotonic(), result)
    return result
