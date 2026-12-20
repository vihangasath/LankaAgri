"""Integration tests against the local PostGIS container (skipped when the DB is not running)."""

from typing import Any

import psycopg
import pytest
from agri_pipelines.load import postgres as pg


@pytest.fixture
def conn():  # type: ignore[no-untyped-def]
    try:
        c = pg.connect()
    except psycopg.OperationalError:
        pytest.skip("local Postgres not running (docker compose -f infra/docker-compose.yml up -d)")
    yield c
    c.rollback()
    c.close()


def _fails(conn: psycopg.Connection, sql: str, params: tuple[Any, ...] = ()) -> bool:
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
        return False
    except psycopg.errors.IntegrityError:
        return True
    finally:
        conn.rollback()


def test_reference_counts_match_gazetteer(conn) -> None:  # type: ignore[no-untyped-def]
    c = pg.table_counts(conn)
    assert c["geo.provinces"] == 9 and c["geo.districts"] == 25 and c["geo.locations"] == 339


def test_unverified_fertilizer_row_rejected(conn) -> None:  # type: ignore[no-untyped-def]
    sql = (
        "INSERT INTO agri.fertilizer_recommendations "
        "(crop_id, fertilizer, source_url, publication_year, verified_by, verified_at) "
        "VALUES ('paddy', 'urea', 'http://x', 2020, %s, %s)"
    )
    assert _fails(conn, sql, (None, None))


def test_aggregate_below_k5_rejected(conn) -> None:  # type: ignore[no-untyped-def]
    sql = (
        "INSERT INTO app.report_aggregates (level, target_id, season_id, crop_id, metric, n_reporters) "
        "VALUES ('district', 'LKA.007.001', '2025-YALA', 'paddy', 'yield_kg_acre', %s)"
    )
    assert _fails(conn, sql, (4,))


def test_harvest_before_planting_rejected(conn) -> None:  # type: ignore[no-untyped-def]
    sql = (
        "INSERT INTO app.farmer_reports (report_id, planting_date, harvest_date) "
        "VALUES (gen_random_uuid(), '2025-03-01', '2025-02-01')"
    )
    assert _fails(conn, sql)


def test_loads_are_idempotent(conn) -> None:  # type: ignore[no-untyped-def]
    before = pg.table_counts(conn)
    pg.load_reference(conn)
    conn.rollback()
    assert pg.table_counts(conn) == before
