from pathlib import Path

import pandas as pd
import pdfplumber
import pytest
from agri_pipelines.clean import names
from agri_pipelines.sources import dcs_paddy as d
from agri_pipelines.validate import schemas

PDF = Path(__file__).parent / "fixtures" / "dcs_paddy_2024-25-MAHA_metric.pdf"


@pytest.fixture(scope="module")
def parsed() -> pd.DataFrame:
    with pdfplumber.open(PDF) as pdf:
        text = pdf.pages[0].extract_text()
    return d.parse_text(text, "2024-25-MAHA", "https://example.invalid/x.pdf").rows


def test_season_slugs() -> None:
    assert d.season_id_from_slug("2024-2025Maha") == "2024-25-MAHA"
    assert d.season_id_from_slug("1999-2000Maha") == "1999-00-MAHA"
    assert d.season_id_from_slug("2024Yala") == "2024-YALA"
    with pytest.raises(d.ParseError):
        d.season_id_from_slug("2024-2026Maha")


def test_exact_values_matale(parsed: pd.DataFrame) -> None:
    m = parsed[parsed["district_name"] == "MATALE"].set_index("irrigation_type")
    assert m.loc["all", "sown_ha"] == 17789 and m.loc["all", "harvested_ha"] == 17779
    assert m.loc["major", "yield_kg_ha"] == 4649 and m.loc["rainfed", "yield_kg_ha"] == 4447
    assert m.loc["all", "production_t"] == 72064 and m.loc["all", "nett_harvested_ha"] == 15989


def test_dash_is_null_not_zero(parsed: pd.DataFrame) -> None:
    galle = parsed[(parsed["district_name"] == "GALLE") & (parsed["irrigation_type"] == "major")].iloc[0]
    assert pd.isna(galle["sown_ha"]) and pd.isna(galle["yield_kg_ha"])


def test_25_districts_all_map_to_ids(parsed: pd.DataFrame) -> None:
    ids = parsed["district_name"].map(names.district_id)
    assert ids.nunique() == 25 and ids.str.startswith("LKA.").all()


def test_production_check_and_schema(parsed: pd.DataFrame) -> None:
    assert d.check_production(parsed) == []
    full = parsed.assign(district_id=parsed["district_name"].map(names.district_id), is_estimated=False)
    for c in ("sown_ha", "harvested_ha", "yield_kg_ha", "production_t", "nett_harvested_ha"):
        full[c] = full[c].astype(float)
    schemas.crop_stats.validate(full)


def test_production_check_catches_bad_number(parsed: pd.DataFrame) -> None:
    bad = parsed.copy()
    bad.loc[(bad["district_name"] == "MATALE") & (bad["irrigation_type"] == "all"), "production_t"] = 10.0
    assert any("MATALE" in p for p in d.check_production(bad))


def test_wrong_layout_fails_loudly() -> None:
    with pytest.raises(d.ParseError):
        d.parse_text("COLOMBO 1 2 3\nGAMPAHA 4 5", "2000-YALA", "x")


def test_page_and_index_parsing() -> None:
    page = '<a href="">back</a>\n<iframe src="https://x.example/a/Yala2024Metric.pdf" width="100%"></iframe>'
    assert d.pdf_url_from_page(page).endswith("Yala2024Metric.pdf")
    base = (
        "https://www.statistics.gov.lk/Agriculture/StaticalInformation/PaddyStatistics/MetricUnits/IncludingMahaweli/"
    )
    idx = f'<a href="{base}2024Yala">View</a><a href="{base}2024-2025Maha">View</a>'
    assert [s for s, _ in d.list_season_pages(idx)] == ["2024-25-MAHA", "2024-YALA"]


def _text(name: str) -> str:
    with pdfplumber.open(Path(__file__).parent / "fixtures" / name) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


def test_underscore_nil_layout_2023_24() -> None:
    r = d.parse_text(_text("dcs_paddy_2023-24-MAHA_metric.pdf"), "2023-24-MAHA", "x").rows
    galle = r[(r["district_name"] == "GALLE") & (r["irrigation_type"] == "major")].iloc[0]
    assert pd.isna(galle["sown_ha"])
    assert r["coverage_note"].isna().all()


def test_special_areas_skipped_and_flagged_2016_17() -> None:
    r = d.parse_text(_text("dcs_paddy_2016-17-MAHA_metric.pdf"), "2016-17-MAHA", "x").rows
    assert r["district_name"].nunique() == 25
    assert not r["district_name"].str.contains("MAHAWELI|UDA").any()
    assert (r["coverage_note"] == "excludes_mahaweli_h_udawalawe").all()
    ampara = r[(r["district_name"] == "AMPARA") & (r["irrigation_type"] == "all")]
    assert len(ampara) == 1  # footnote asterisk stripped from the name


def test_old_garbled_layout_is_rejected_not_guessed() -> None:
    with pytest.raises(d.ParseError):
        d.parse_text(_text("dcs_paddy_2010-11-MAHA_metric_unparseable.pdf"), "2010-11-MAHA", "x")


def test_zero_yield_on_empty_scheme_is_nil() -> None:
    r = d.parse_text(_text("dcs_paddy_2023-24-MAHA_metric.pdf"), "2023-24-MAHA", "x").rows
    assert not (r["yield_kg_ha"] == 0).any()
    line = "JAFFNA 0 0 9,000 9,000 0 0 8,000 8,000 0 0 2,500 2,500 7,000 17,500"
    rows = _text("dcs_paddy_2024-25-MAHA_metric.pdf").splitlines()
    text = "\n".join(rows[:5] + [line] + rows[6:])
    parsed = d.parse_text(text.replace("JAFFNA - - 11,352", "JAFFNA - - 11,352"), "2024-25-MAHA", "x").rows
    j = parsed[(parsed["district_name"] == "JAFFNA") & (parsed["irrigation_type"] == "major")].iloc[0]
    assert pd.isna(j["yield_kg_ha"])
