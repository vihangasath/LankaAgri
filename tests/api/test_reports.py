import uuid
from datetime import date
from typing import Any

import pandas as pd
import psycopg
import pytest
from agri_pipelines.load import postgres as pg
from pydantic import ValidationError

from api.services import aggregates, reports, units

CROPS = {"paddy", "maize", "big_onion", "green_chilli", "beans"}


def _r(**kw: Any) -> reports.ReportIn:
    base: dict[str, Any] = {
        "report_id": uuid.uuid4(),
        "farm_id": uuid.uuid4(),
        "season_id": "2025-YALA",
        "crop_id": "paddy",
    }
    return reports.ReportIn(**(base | kw))


# --- pure logic -----------------------------------------------------------------------------------
def test_units() -> None:
    assert units.area_to_acres(160, "perch") == pytest.approx(1.0)
    assert units.area_to_acres(1, "ha") == pytest.approx(2.4710538, rel=1e-6)
    assert units.quantity_to_kg(10, "bag", bag_kg=50) == 500
    assert units.price_to_rs_per_kg(4000, "bag", bag_kg=50) == 80
    with pytest.raises(units.UnitError):
        units.quantity_to_kg(10, "bag")  # bag size unknown -> never guessed
    with pytest.raises(units.UnitError):
        units.quantity_to_kg(10, "bushel")  # bushel weight unverified -> client must supply it


def test_normalise_flags_and_conversions() -> None:
    row = reports.normalise(_r(area=1, area_unit="acre", quantity=1800, sale_price=90), CROPS)
    assert row["area_acres"] == 1 and row["quantity_kg"] == 1800 and row["status"] == "active"
    assert "price_unchecked" in row["quality_flags"]
    bad = reports.normalise(_r(area=1, quantity=9000), CROPS)
    assert "yield_out_of_range" in bad["quality_flags"] and bad["status"] == "flagged"
    maize = reports.normalise(_r(crop_id="maize", area=1, quantity=9000), CROPS)
    assert "yield_unchecked" in maize["quality_flags"]  # no documented range -> no invented limit


def test_input_validation() -> None:
    with pytest.raises(ValidationError):
        _r(planting_date=date(2025, 3, 1), harvest_date=date(2025, 2, 1))
    with pytest.raises(ValidationError):
        _r(buyer_type="alien")
    with pytest.raises(ValueError, match="sold quantity"):
        reports.normalise(_r(quantity=100, sold_quantity=200), CROPS)
    with pytest.raises(ValueError, match="unknown crop"):
        reports.normalise(_r(crop_id="durian"), CROPS)


def test_outlier_flagging_and_k_threshold() -> None:
    vals = [1000.0, 1050, 980, 1020, 1010, 990, 9000]
    df = pd.DataFrame({"g": "a", "v": vals})
    assert aggregates.flag_outliers(df, "v", ["g"]).tolist() == [False] * 6 + [True]
    small = pd.DataFrame({"g": "a", "v": [1.0, 2, 3, 900]})
    assert not aggregates.flag_outliers(small, "v", ["g"]).any()  # < 5 rows: no basis to flag


def _agg_frame(n_users: int, reports_per_user: int = 1) -> pd.DataFrame:
    rows = [
        {"user_id": f"u{u}", "season_id": "2025-YALA", "crop_id": "paddy", "district_id": "D", "status": "active",
         "price": 80.0 + u, "reliability": 0.5}
        for u in range(n_users) for _ in range(reports_per_user)
    ]  # fmt: skip
    return pd.DataFrame(rows)


def test_k_anonymity_counts_distinct_users_not_reports() -> None:
    one_user_many = _agg_frame(1, reports_per_user=20)
    assert aggregates.aggregate(one_user_many, "price_rs_kg", "price", "district_id", "district").empty
    four = _agg_frame(4, 5)
    assert aggregates.aggregate(four, "price_rs_kg", "price", "district_id", "district").empty
    five = aggregates.aggregate(_agg_frame(5), "price_rs_kg", "price", "district_id", "district")
    assert len(five) == 1 and five["n_reporters"].iloc[0] == 5 and five["p50"].iloc[0] == 82.0


def test_flagged_reports_excluded_from_aggregates() -> None:
    df = _agg_frame(6)
    df.loc[0, "status"] = "flagged"
    df.loc[1, "status"] = "flagged"
    assert aggregates.aggregate(df, "price_rs_kg", "price", "district_id", "district").empty  # only 4 left


# --- database (rolled back) -----------------------------------------------------------------------
@pytest.fixture
def conn():  # type: ignore[no-untyped-def]
    try:
        c = pg.connect()
    except psycopg.OperationalError:
        pytest.skip("local Postgres not running")
    yield c
    c.rollback()
    c.close()


CONSENT_SQL = (
    "INSERT INTO app.consents (user_id, consent_version, purpose, granted, language) VALUES (%s, 'v1', %s, true, 'en')"
)


def _mk_user(conn, location_id: str, consent: bool = True, research: bool = True):  # type: ignore[no-untyped-def]
    uid, farm = str(uuid.uuid4()), str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute("INSERT INTO app.users (user_id, preferred_language) VALUES (%s, 'en')", (uid,))
        cur.execute(
            "INSERT INTO app.farms (farm_id, user_id, location_id, area_acres) VALUES (%s, %s, %s, 2)",
            (farm, uid, location_id),
        )
        if consent:
            cur.execute(CONSENT_SQL, (uid, "farm_record"))
        if research:
            cur.execute(CONSENT_SQL, (uid, "aggregate_research"))
    return uid, farm


def _loc(conn) -> str:  # type: ignore[no-untyped-def]
    with conn.cursor() as cur:
        cur.execute("SELECT location_id FROM geo.locations WHERE district_id = 'LKA.007.001' LIMIT 1")
        return str(cur.fetchone()[0])


def test_report_requires_consent_and_ownership_and_is_idempotent(conn) -> None:  # type: ignore[no-untyped-def]
    loc = _loc(conn)
    uid, farm = _mk_user(conn, loc, consent=False)
    rep = _r(farm_id=uuid.UUID(farm), area=2, quantity=3000)
    with pytest.raises(reports.ConsentError):
        reports.create_report(conn, uid, rep, CROPS)
    other, _ = _mk_user(conn, loc)
    with pytest.raises(PermissionError, match="does not belong"):
        reports.create_report(conn, other, rep, CROPS)
    with conn.cursor() as cur:
        cur.execute(CONSENT_SQL, (uid, "farm_record"))
    rid, created = reports.create_report(conn, uid, rep, CROPS)
    assert created and rid == str(rep.report_id)
    assert reports.create_report(conn, uid, rep, CROPS) == (rid, False)  # offline retry does not duplicate
    with conn.cursor() as cur:  # withdrawal blocks new reports
        cur.execute(
            "UPDATE app.consents SET withdrawn_at = now() WHERE user_id = %s AND purpose = 'farm_record'", (uid,)
        )
    with pytest.raises(reports.ConsentError):
        reports.create_report(conn, uid, _r(farm_id=uuid.UUID(farm), area=2, quantity=3000), CROPS)


def test_nightly_job_enforces_k5_flags_outliers_and_honours_withdrawal(conn) -> None:  # type: ignore[no-untyped-def]
    loc = _loc(conn)
    with conn.cursor() as cur:
        cur.execute("DELETE FROM app.report_aggregates")
    users = []
    for i in range(7):
        uid, farm = _mk_user(conn, loc)
        users.append(uid)
        price = 90.0 if i < 6 else 900.0  # the 7th is a wild outlier
        reports.create_report(
            conn, uid, _r(farm_id=uuid.UUID(farm), area=2, quantity=3000, sale_price=price + i), CROPS
        )
    out = aggregates.run_nightly(conn)
    assert out["newly_flagged"] >= 1
    with conn.cursor() as cur:
        cur.execute("SELECT n_reporters, p50 FROM app.report_aggregates WHERE metric = 'price_rs_kg'")
        n, p50 = cur.fetchone()
    assert n == 6 and 90 <= float(p50) <= 96  # outlier excluded
    with conn.cursor() as cur:  # two users withdraw research consent -> only 4 remain -> nothing may be published
        cur.execute(
            "UPDATE app.consents SET withdrawn_at = now() "
            "WHERE purpose = 'aggregate_research' AND user_id = ANY(%s::uuid[])",
            (users[:2],),
        )
    aggregates.run_nightly(conn)
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM app.report_aggregates WHERE metric = 'price_rs_kg'")
        assert cur.fetchone()[0] == 0
