from datetime import date

import pytest
from agri_pipelines import seasons
from agri_pipelines.clean import names
from agri_pipelines.provenance import Provenance, now_utc


def test_season_ids() -> None:
    assert seasons.maha(2025).season_id == "2025-26-MAHA"
    assert seasons.yala(2026).season_id == "2026-YALA"
    assert seasons.maha(1999).season_id == "1999-00-MAHA"


def test_season_for_dates() -> None:
    assert seasons.season_for(date(2026, 12, 19)).season_id == "2026-27-MAHA"
    assert seasons.season_for(date(2027, 2, 1)).season_id == "2026-27-MAHA"
    assert seasons.season_for(date(2027, 5, 1)).season_id == "2027-YALA"


def test_next_season() -> None:
    assert seasons.next_season(seasons.maha(2026)).season_id == "2027-YALA"
    assert seasons.next_season(seasons.yala(2027)).season_id == "2027-28-MAHA"


def test_district_alias_and_unmapped() -> None:
    assert names.district_id("A'pura") == "LKA.007.001"
    assert names.district_id("matale") == "LKA.002.002"
    with pytest.raises(names.UnmappedNameError):
        names.district_id("Atlantis")


def test_crop_alias() -> None:
    assert names.crop_id("Big Onion") == "big_onion"


def test_estimated_requires_known_method() -> None:
    with pytest.raises(ValueError):
        Provenance("x", None, now_utc(), is_estimated=True, estimation_method="made_up")
    with pytest.raises(ValueError):
        Provenance("x", None, now_utc(), is_estimated=True)
    Provenance("x", None, now_utc(), is_estimated=True, estimation_method="ccpi_inflate")


def test_extract_urls_skips_patterns() -> None:
    from agri_pipelines.urlcheck import extract_urls

    text = "see https://a.example/x.pdf, and https://b.example/price_report_YYYYMMDD_e.pdf."
    assert extract_urls(text) == ["https://a.example/x.pdf"]
