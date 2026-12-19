"""DCS Paddy Statistics (district x season, by irrigation type). Metric units, including Mahaweli.

Index page -> one HTML page per season -> iframe -> one PDF. Parsed from the PDF text layer; a season whose layout
does not parse exactly is reported as a failure and skipped - never guessed (CLAUDE.md rule 1).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import pandas as pd

INDEX_URL = "https://www.statistics.gov.lk/Agriculture/StaticalInformation/PaddyStatistics"
_LINK = re.compile(
    r'href="(https://www\.statistics\.gov\.lk/Agriculture/StaticalInformation/PaddyStatistics/MetricUnits/IncludingMahaweli/([0-9A-Za-z-]+))"'
)
_IFRAME = re.compile(r'<iframe[^>]+src="([^"]+\.pdf)"', re.I)
_NUM = re.compile(r"^(?:\d{1,3}(?:,\d{3})*|\d+)(?:\.\d+)?$")
IRRIGATION = ["major", "minor", "rainfed", "all"]
EXPECTED_DISTRICTS = 25


class ParseError(ValueError):
    pass


def season_id_from_slug(slug: str) -> str:
    """'2024-2025Maha' -> '2024-25-MAHA'; '2024Yala' -> '2024-YALA'."""
    m = re.fullmatch(r"(\d{4})-(\d{4})Maha", slug)
    if m:
        y1, y2 = int(m.group(1)), int(m.group(2))
        if y2 != y1 + 1:
            raise ParseError(f"odd Maha slug {slug}")
        return f"{y1}-{y2 % 100:02d}-MAHA"
    m = re.fullmatch(r"(\d{4})Yala", slug)
    if m:
        return f"{m.group(1)}-YALA"
    raise ParseError(f"unrecognised season slug {slug!r}")


def list_season_pages(index_html: str) -> list[tuple[str, str]]:
    seen: dict[str, str] = {}
    for url, slug in _LINK.findall(index_html):
        seen.setdefault(season_id_from_slug(slug), url)
    return sorted(seen.items())


def pdf_url_from_page(page_html: str) -> str:
    m = _IFRAME.search(page_html)
    if not m:
        raise ParseError("no PDF iframe on season page")
    return m.group(1)


NIL = {"-", "_"}  # DCS uses "-" in some years and "_" in others for nil
SPECIAL_AREAS = {"UDAWALAWE", "MAHAWELI'H'", "MAHAWELIH"}  # reported as separate rows in some seasons (not districts)


def _is_num(tok: str) -> bool:
    return tok in NIL or bool(_NUM.match(tok))


def _val(tok: str) -> float | None:
    if tok in NIL:
        return None  # nil kept null rather than asserting 0
    return float(tok.replace(",", ""))


@dataclass
class ParsedSeason:
    rows: pd.DataFrame
    districts_found: int


def parse_text(text: str, season_id: str, source_url: str) -> ParsedSeason:
    """14 numeric columns per district: sown x4, harvested x4, yield x4 (maj/min/rain/avg), nett ha, production."""
    out: list[dict[str, Any]] = []
    special_seen = False
    for line in text.splitlines():
        toks = line.split()
        first_num = next((i for i, t in enumerate(toks) if _is_num(t)), None)
        if first_num is None or first_num == 0:
            continue
        name = " ".join(t for t in toks[:first_num] if t.strip("*"))  # drop footnote markers like "AMPARA *"
        nums = toks[first_num:]
        if len(nums) != 14 or not all(_is_num(t) for t in nums):
            continue
        key = name.upper().replace(" ", "")
        if key in SPECIAL_AREAS:
            special_seen = True
            continue
        if not key.isalpha() or key in {"TOTAL", "SRILANKA"}:
            continue
        v = [_val(t) for t in nums]
        for k in range(4):  # yield 0 on an empty scheme type means "no crop here", not a crop failure -> nil
            if v[8 + k] == 0 and not v[4 + k]:
                v[8 + k] = None
        for k, irr in enumerate(IRRIGATION):
            out.append(
                {
                    "district_name": name,
                    "season_id": season_id,
                    "crop_id": "paddy",
                    "irrigation_type": irr,
                    "sown_ha": v[k],
                    "harvested_ha": v[4 + k],
                    "yield_kg_ha": v[8 + k],
                    "production_t": v[13] if irr == "all" else None,
                    "nett_harvested_ha": v[12] if irr == "all" else None,
                    "source_url": source_url,
                    "coverage_note": "excludes_mahaweli_h_udawalawe" if special_seen else None,
                }
            )
    df = pd.DataFrame(out)
    if special_seen:  # the flag applies to every row of the season, including rows parsed before the special line
        df["coverage_note"] = "excludes_mahaweli_h_udawalawe"
    n = df["district_name"].nunique() if len(df) else 0
    if n != EXPECTED_DISTRICTS:
        raise ParseError(f"{season_id}: parsed {n} district rows, expected {EXPECTED_DISTRICTS}")
    return ParsedSeason(df, n)


def check_production(df: pd.DataFrame, tol: float = 0.05) -> list[str]:
    """production ~= nett harvested ha x average yield (docs/03). Returns problem descriptions."""
    a = df[df["irrigation_type"] == "all"].dropna(subset=["nett_harvested_ha", "yield_kg_ha", "production_t"])
    calc = a["nett_harvested_ha"] * a["yield_kg_ha"] / 1000
    bad = a[(calc - a["production_t"]).abs() > tol * a["production_t"].clip(lower=1)]
    return [
        f"{r.district_name}: production {r.production_t} vs computed {c:.0f}"
        for r, c in zip(bad.itertuples(), calc[bad.index], strict=True)
    ]


def ingest(limit: int | None = None) -> tuple[pd.DataFrame, list[dict[str, str]]]:
    """Download (politely, cached) and parse every listed season. Returns (rows, failures)."""
    import httpx
    import pdfplumber

    from agri_pipelines.clean import names
    from agri_pipelines.raw import fetch_raw
    from agri_pipelines.validate import schemas

    index = fetch_raw("dcs_paddy", INDEX_URL, "index.html").read_text(errors="ignore")
    seasons = list_season_pages(index)
    if limit:
        seasons = seasons[-limit:]
    frames: list[pd.DataFrame] = []
    failures: list[dict[str, str]] = []
    for sid, page_url in seasons:
        try:
            page = fetch_raw("dcs_paddy", page_url, f"{sid}.page.html").read_text(errors="ignore")
            pdf_url = pdf_url_from_page(page)
            pdf_path = fetch_raw("dcs_paddy", pdf_url, f"{sid}.pdf")
            with pdfplumber.open(pdf_path) as pdf:
                text = "\n".join((pg.extract_text() or "") for pg in pdf.pages)
            parsed = parse_text(text, sid, pdf_url)
            df = parsed.rows.copy()
            df["district_id"] = df["district_name"].map(names.district_id)
            problems = check_production(df)
            if problems:
                raise ParseError("; ".join(problems[:3]))
            frames.append(df)
        except (ParseError, names.UnmappedNameError, httpx.HTTPError, OSError) as exc:
            failures.append({"season_id": sid, "url": page_url, "error": f"{type(exc).__name__}: {exc}"})
    if not frames:
        raise ParseError("no season parsed")
    out = pd.concat(frames, ignore_index=True)
    out["is_estimated"] = False
    out["source_id"] = "dcs_paddy"
    for c in ("sown_ha", "harvested_ha", "yield_kg_ha", "production_t", "nett_harvested_ha"):
        out[c] = out[c].astype(float)
    schemas.crop_stats.validate(out)
    return out, failures
