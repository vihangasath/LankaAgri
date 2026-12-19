"""Extreme-event catalogue from news/report text (docs/02 section F).

Rules (CLAUDE.md + docs/02): news gives EVENTS, never numbers we then use as data. Everything extracted here is stored
as review_status='pending' and only a human (admin console) can approve it. The extractor is pluggable: the default is a
conservative keyword matcher (no network, no cost). An LLM extractor could implement the same Protocol later,
but that costs money, so it is NOT wired in; ask the owner first.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol

import pandas as pd

EVENT_TYPES = ("flood", "drought", "landslide", "cyclone", "pest_outbreak", "heavy_rain", "heatwave")

# English keywords only: Sinhala/Tamil news needs a reviewed lexicon (left to the native-speaker review step).
KEYWORDS: dict[str, tuple[str, ...]] = {
    "flood": ("flood", "flooded", "inundat"),
    "drought": ("drought", "dry spell", "water shortage"),
    "landslide": ("landslide", "land slip", "earth slip"),
    "cyclone": ("cyclone", "tropical storm", "depression"),
    "pest_outbreak": ("armyworm", "pest outbreak", "locust", "brown planthopper", "blast disease"),
    "heavy_rain": ("heavy rain", "torrential"),
    "heatwave": ("heatwave", "heat wave", "extreme heat"),
}
CROP_WORDS = {"paddy": ("paddy", "rice"), "maize": ("maize", "corn"), "big_onion": ("onion",),
              "green_chilli": ("chilli", "chili"), "beans": ("beans",)}  # fmt: skip
METHOD = "rule_keyword_extracted"


@dataclass
class Document:
    url: str
    publisher: str
    published_at: date
    text: str


@dataclass
class ExtractedEvent:
    event_type: str
    published_at: date
    district_ids: list[str]
    crops_affected: list[str]
    quote: str
    url: str
    publisher: str
    confidence: float
    reasons: list[str] = field(default_factory=list)


class Extractor(Protocol):
    def extract(self, doc: Document) -> list[ExtractedEvent]: ...


def _district_lookup(districts: pd.DataFrame) -> dict[str, str]:
    """lower-case English district name -> district_id. Exact names only: a wrong location is worse than none."""
    return {str(r.name_en).strip().lower(): str(r.district_id) for r in districts.itertuples()}


class KeywordExtractor:
    """Sentence-level matching. Low confidence by design (0.3, +0.2 named district, +0.1 per crop mention)."""

    def __init__(self, districts: pd.DataFrame) -> None:
        self._districts = _district_lookup(districts)

    def extract(self, doc: Document) -> list[ExtractedEvent]:
        out: list[ExtractedEvent] = []
        for sent in re.split(r"(?<=[.!?])\s+", doc.text):
            low = sent.lower()
            for etype, words in KEYWORDS.items():
                if not any(w in low for w in words):
                    continue
                dists = sorted({d for name, d in self._districts.items() if re.search(rf"\b{re.escape(name)}\b", low)})
                crops = sorted(c for c, ws in CROP_WORDS.items() if any(w in low for w in ws))
                conf = round(min(0.3 + (0.2 if dists else 0) + 0.1 * len(crops), 0.7), 2)  # never "certain"
                reasons = ["keyword_match", "district_named" if dists else "no_district"]
                out.append(
                    ExtractedEvent(
                        event_type=etype,
                        published_at=doc.published_at,
                        district_ids=dists,
                        crops_affected=crops,
                        quote=sent.strip()[:500],
                        url=doc.url,
                        publisher=doc.publisher,
                        confidence=conf,
                        reasons=reasons,
                    )
                )
        return out


def store(conn: Any, events: list[ExtractedEvent]) -> int:
    """Insert as PENDING. An event without a named district is still stored (for the reviewer) but has no locations."""
    n = 0
    with conn.cursor() as cur:
        for e in events:
            cur.execute(
                "INSERT INTO evt.events (event_type, start_date, crops_affected, review_status, confidence, source_id, "
                "estimation_method) VALUES (%s, %s, %s, 'pending', %s, 'news', %s) RETURNING event_id",
                (e.event_type, e.published_at, e.crops_affected or None, e.confidence, METHOD),
            )
            row = cur.fetchone()
            assert row is not None
            eid = row[0]
            for d in e.district_ids:
                cur.execute("INSERT INTO evt.event_locations VALUES (%s, 'district', %s)", (eid, d))
            cur.execute(
                "INSERT INTO evt.event_sources (event_id, url, publisher, published_at, quote) "
                "VALUES (%s, %s, %s, %s, %s)",
                (eid, e.url, e.publisher, e.published_at, e.quote),
            )
            n += 1
    return n


def approve(conn: Any, event_id: int, reviewer: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE evt.events SET review_status = 'approved', reviewed_by = %s, reviewed_at = now(), "
            "estimation_method = 'llm_extracted_reviewed' WHERE event_id = %s AND review_status = 'pending'",
            (reviewer, event_id),
        )


def rain_crosscheck(event_type: str, rain_mm_window: float | None, anomaly_z: float | None) -> str:
    """docs/02 A4: does gridded rainfall agree? Disagreement goes to a review list, never auto-corrected."""
    if rain_mm_window is None and anomaly_z is None:
        return "no_weather_data"
    if event_type in ("flood", "heavy_rain"):
        return "agrees" if rain_mm_window is not None and rain_mm_window >= 100 else "disagrees_review"
    if event_type == "drought":
        return "agrees" if anomaly_z is not None and anomaly_z <= -0.5 else "disagrees_review"
    return "not_checkable"
