from datetime import date

import pandas as pd
import pytest
from agri_pipelines.events import extract as ev

DISTRICTS = pd.DataFrame({"district_id": ["LKA.007.001", "LKA.007.002"], "name_en": ["Anuradhapura", "Polonnaruwa"]})


def _doc(text: str) -> ev.Document:
    return ev.Document("https://example.org/a", "Example News", date(2025, 12, 1), text)


def test_flood_with_district_and_crop() -> None:
    out = ev.KeywordExtractor(DISTRICTS).extract(_doc("Heavy flooding hit Anuradhapura. Paddy fields were inundated."))
    flood = [e for e in out if e.event_type == "flood"]
    assert flood and flood[0].district_ids == ["LKA.007.001"] and flood[0].confidence <= 0.7
    assert any("paddy" in e.crops_affected for e in flood)


def test_no_district_is_kept_for_review_but_unlocated() -> None:
    out = ev.KeywordExtractor(DISTRICTS).extract(_doc("A drought is expected to continue."))
    assert len(out) == 1 and out[0].district_ids == [] and "no_district" in out[0].reasons


def test_no_fuzzy_district_matching() -> None:
    out = ev.KeywordExtractor(DISTRICTS).extract(_doc("Flood warning near Anuradhapuram town."))
    assert out[0].district_ids == []  # \b word match: a near-name is not a match


def test_irrelevant_text_gives_nothing() -> None:
    assert ev.KeywordExtractor(DISTRICTS).extract(_doc("The market opened normally today.")) == []


@pytest.mark.parametrize(
    ("etype", "rain", "z", "expected"),
    [
        ("flood", 180.0, None, "agrees"),
        ("flood", 20.0, None, "disagrees_review"),
        ("drought", None, -1.2, "agrees"),
        ("drought", None, 0.8, "disagrees_review"),
        ("flood", None, None, "no_weather_data"),
        ("pest_outbreak", 10.0, 0.0, "not_checkable"),
    ],
)
def test_rain_crosscheck(etype: str, rain: float | None, z: float | None, expected: str) -> None:
    assert ev.rain_crosscheck(etype, rain, z) == expected


def test_store_pending_then_approve() -> None:
    import psycopg
    from agri_pipelines.load import postgres as pg

    try:
        conn = pg.connect()
    except psycopg.OperationalError:
        pytest.skip("local Postgres not running")
    try:
        e = ev.KeywordExtractor(DISTRICTS).extract(_doc("Flood in Anuradhapura destroyed paddy."))
        assert ev.store(conn, e) == len(e)
        with conn.cursor() as cur:
            cur.execute("SELECT event_id, review_status FROM evt.events ORDER BY event_id DESC LIMIT 1")
            row = cur.fetchone()
            assert row is not None
            eid, status = row
            assert status == "pending"
            ev.approve(conn, eid, "tester")
            cur.execute("SELECT review_status, reviewed_by FROM evt.events WHERE event_id = %s", (eid,))
            assert cur.fetchone() == ("approved", "tester")
    finally:
        conn.rollback()
        conn.close()
