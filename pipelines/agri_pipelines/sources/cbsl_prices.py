"""CBSL daily price reports: MANUAL-DROP ingestion skeleton.

cbslweb returns 403 "Not Allowed" to automated clients (even robots.txt), so per CLAUDE.md rule 19 we do not scrape it
and do not disguise the client. A human downloads report PDFs into data/manual/cbsl_price_reports/ (any filename) and
this module: (1) copies each into the immutable raw cache with a manifest, (2) dumps the text layer to data/interim
so the layout can be inspected, (3) REFUSES to emit prices until a parser for that layout exists and has a test built
from a saved real sample (rule 22). No parser is written here on purpose: with no real sample available, any parser
would be a guess at column positions and could silently produce wrong prices.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from agri_pipelines import config
from agri_pipelines.provenance import now_utc

SOURCE_ID = "cbsl_daily_prices"
DROP_DIR = config.DATA / "manual" / "cbsl_price_reports"
KNOWN_LAYOUTS: dict[str, object] = {}  # layout fingerprint -> parser; empty until a real sample has been studied


class NoParserForLayout(RuntimeError):
    pass


@dataclass
class DroppedReport:
    path: Path
    sha256: str
    raw_path: Path
    text_path: Path
    n_pages: int
    fingerprint: str


def fingerprint(first_page_text: str) -> str:
    """Coarse layout fingerprint: the header lines, whitespace-normalised. Changes when CBSL changes the template."""
    head = " ".join(" ".join(first_page_text.split()).split(" ")[:12]).lower()
    return hashlib.sha1(head.encode()).hexdigest()[:12]  # noqa: S324 - not a security use


def register(pdf: Path, today: str | None = None) -> DroppedReport:
    """Copy into data/raw/cbsl_daily_prices/<date>/ (never overwrites), dump text, return a summary."""
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    day = today or now_utc().date().isoformat()
    raw_dir = config.RAW / SOURCE_ID / day
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw = raw_dir / pdf.name
    if raw.exists():
        if hashlib.sha256(raw.read_bytes()).hexdigest() != digest:
            raise FileExistsError(f"{raw} already exists with different content; raw files are never overwritten")
    else:
        shutil.copy2(pdf, raw)
        manifest = {"source_url": "manual_download", "sha256": digest, "retrieved_at": now_utc().isoformat(),
                    "note": "downloaded by a human; site blocks automated access"}  # fmt: skip
        raw.with_name(raw.name + ".manifest.json").write_text(json.dumps(manifest, indent=2))
    with pdfplumber.open(raw) as doc:
        pages = [(p.extract_text() or "") for p in doc.pages]
    text_dir = config.INTERIM / SOURCE_ID
    text_dir.mkdir(parents=True, exist_ok=True)
    text_path = text_dir / (pdf.stem + ".txt")
    text_path.write_text("\n\f\n".join(pages))
    return DroppedReport(pdf, digest, raw, text_path, len(pages), fingerprint(pages[0] if pages else ""))


def parse(report: DroppedReport) -> None:
    """Emit prices only for a known layout. Today none is known, so this always refuses."""
    if report.fingerprint not in KNOWN_LAYOUTS:
        raise NoParserForLayout(
            f"layout {report.fingerprint} of {report.path.name} has no parser. Inspect {report.text_path}, "
            "add a parser plus a test using this file as a fixture, then register its fingerprint in KNOWN_LAYOUTS."
        )
