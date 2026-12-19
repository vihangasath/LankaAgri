"""Polite, idempotent raw downloader: data/raw/<source>/<YYYY-MM-DD>/ (CLAUDE.md rules 17, 19)."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

from agri_pipelines import config

_last_request: dict[str, float] = {}
MAX_ATTEMPTS = 3


def _throttle(host: str, gap: float) -> None:
    wait = _last_request.get(host, 0.0) + gap - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_request[host] = time.monotonic()


def fetch_raw(
    source_id: str,
    url: str,
    filename: str,
    *,
    params: dict[str, str] | None = None,
    on: date | None = None,
    client: httpx.Client | None = None,
    min_gap_s: float = config.MIN_REQUEST_GAP_S,
) -> Path:
    """Download `url` once per day. An existing file is never overwritten - it is returned as is."""
    day = (on or datetime.now(UTC).date()).isoformat()
    folder = config.RAW / source_id / day
    target = folder / filename
    if target.exists():
        return target
    folder.mkdir(parents=True, exist_ok=True)
    own = client is None
    http = client or httpx.Client(headers={"User-Agent": config.user_agent()}, timeout=60, follow_redirects=True)
    try:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            _throttle(httpx.URL(url).host, min_gap_s)
            resp = http.get(url, params=params)
            if resp.status_code != 429 or attempt == MAX_ATTEMPTS:
                break
            # rate limited: back off politely (honour Retry-After, never less than a minute), then retry
            retry_after = resp.headers.get("Retry-After", "")
            time.sleep(max(60.0 * attempt, float(retry_after) if retry_after.isdigit() else 0.0))
        body = resp.content
        manifest = {
            "url": str(resp.request.url),
            "http_status": resp.status_code,
            "sha256": hashlib.sha256(body).hexdigest(),
            "retrieved_at": datetime.now(UTC).isoformat(),
            "file": filename,
        }
        resp.raise_for_status()
        target.write_bytes(body)
        (folder / f"{filename}.manifest.json").write_text(json.dumps(manifest, indent=2))
        return target
    finally:
        if own:
            http.close()
