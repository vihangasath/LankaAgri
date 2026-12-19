"""Idempotent loaders: upsert by natural key; every load writes a run row. Reference + processed tables -> Postgres."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg

from agri_pipelines import config

DEFAULT_URL = "postgresql://agri:agri@localhost:5432/agri"


def connect() -> psycopg.Connection[Any]:
    url = os.environ.get("DATABASE_URL", DEFAULT_URL).replace("postgresql+psycopg://", "postgresql://")
    return psycopg.connect(url)


def _clean(v: Any) -> Any:
    if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT:
        return None
    if isinstance(v, str) and v == "":
        return None
    if hasattr(v, "item") and not isinstance(v, str):
        return v.item()
    return v


def upsert(conn: psycopg.Connection[Any], table: str, df: pd.DataFrame, keys: Sequence[str]) -> int:
    """INSERT .. ON CONFLICT (keys) DO UPDATE. Returns number of rows sent."""
    if df.empty:
        return 0
    sql_cols = list(df.columns)
    vals = [f"%({c})s" for c in sql_cols]
    updates = [c for c in sql_cols if c not in keys]
    sql = (
        f"INSERT INTO {table} ({', '.join(sql_cols)}) VALUES ({', '.join(vals)}) "
        f"ON CONFLICT ({', '.join(keys)}) DO "
        + (f"UPDATE SET {', '.join(f'{c} = EXCLUDED.{c}' for c in updates)}" if updates else "NOTHING")
    )
    records = _records(df)
    with conn.cursor() as cur:
        cur.executemany(sql, records)
    return len(records)


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return [{str(k): _clean(v) for k, v in row.items()} for row in df.to_dict("records")]


def _csv(name: str) -> pd.DataFrame:
    df: pd.DataFrame = pd.read_csv(config.REFERENCE / name, dtype=str, keep_default_na=False)
    return df


def _bool(s: pd.Series) -> pd.Series:
    return s.str.lower().eq("true")


def load_reference(conn: psycopg.Connection[Any]) -> dict[str, int]:
    n: dict[str, int] = {}
    ds = _csv("data_sources.csv")
    ds["max_staleness"] = ds.pop("max_staleness_days").map(lambda d: f"{d} days")
    n["ops.data_sources"] = upsert(conn, "ops.data_sources", ds, ["source_id"])

    prov = _csv("provinces.csv")
    n["geo.provinces"] = upsert(conn, "geo.provinces", prov, ["province_id"])
    dist = _csv("districts.csv")
    dist["is_pilot"] = _bool(dist["is_pilot"])
    n["geo.districts"] = upsert(
        conn,
        "geo.districts",
        dist[["district_id", "province_id", "name_en", "name_si", "name_ta", "is_pilot"]],
        ["district_id"],
    )

    loc = _csv("locations.csv")
    loc["is_pilot"] = _bool(loc["is_pilot"])
    loc["area_km2"] = pd.to_numeric(loc["area_km2"])
    loc["lat"] = pd.to_numeric(loc["lat"])
    loc["lon"] = pd.to_numeric(loc["lon"])
    n["geo.locations"] = _load_locations(conn, loc)

    crops = _csv("crops.csv")
    crops["is_pilot"] = _bool(crops["is_pilot"])
    n["ref.crops"] = upsert(
        conn, "ref.crops", crops[["crop_id", "name_en", "name_si", "name_ta", "category", "is_pilot"]], ["crop_id"]
    )
    n["ref.crop_aliases"] = upsert(conn, "ref.crop_aliases", _csv("crop_aliases.csv"), ["alias"])
    n["ref.seasons"] = upsert(conn, "ref.seasons", _csv("seasons.csv"), ["season_id"])
    aliases = _csv("admin_aliases.csv")[["alias", "level", "target_id"]]
    n["ref.admin_aliases"] = upsert(conn, "ref.admin_aliases", aliases, ["alias"])
    return n


def _load_locations(conn: psycopg.Connection[Any], loc: pd.DataFrame) -> int:
    sql = (
        "INSERT INTO geo.locations (location_id, district_id, name_en, name_si, name_ta, is_pilot, area_km2, centroid) "
        "VALUES (%(location_id)s, %(district_id)s, %(name_en)s, %(name_si)s, %(name_ta)s, %(is_pilot)s, %(area_km2)s, "
        "ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)) "
        "ON CONFLICT (location_id) DO UPDATE SET district_id = EXCLUDED.district_id, name_en = EXCLUDED.name_en, "
        "name_si = EXCLUDED.name_si, name_ta = EXCLUDED.name_ta, is_pilot = EXCLUDED.is_pilot, "
        "area_km2 = EXCLUDED.area_km2, centroid = EXCLUDED.centroid"
    )
    records = _records(loc)
    with conn.cursor() as cur:
        cur.executemany(sql, records)
    return len(records)


def start_run(conn: psycopg.Connection[Any], source_id: str, cadence: str) -> str:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO ops.pipeline_runs (source_id, cadence) VALUES (%s, %s) RETURNING run_id", (source_id, cadence)
        )
        row = cur.fetchone()
    assert row is not None
    return str(row[0])


def finish_run(conn: psycopg.Connection[Any], run_id: str, status: str, rows: int, message: str | None = None) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE ops.pipeline_runs SET finished_at = now(), status = %s, rows_in = %s, rows_out = %s, "
            "message = %s WHERE run_id = %s",
            (status, rows, rows, message, run_id),
        )


def load_crop_stats(conn: psycopg.Connection[Any], csv: Path) -> int:
    df = pd.read_csv(csv)
    df["retrieved_at"] = pd.to_datetime(df["retrieved_at"], utc=True)
    out = df.rename(columns={"pdf_url": "source_url_pdf"})
    out["source_url"] = out["source_url_pdf"]
    out["estimation_method"] = None
    cols = [
        "district_id", "season_id", "crop_id", "irrigation_type", "sown_ha", "harvested_ha", "yield_kg_ha",
        "production_t", "nett_harvested_ha", "coverage_note", "source_id", "source_url", "retrieved_at", "run_id",
        "is_estimated", "estimation_method",
    ]  # fmt: skip
    return upsert(conn, "agri.crop_stats", out[cols], ["district_id", "season_id", "crop_id", "irrigation_type"])


def load_climate_indices(conn: psycopg.Connection[Any], csv: Path) -> int:
    df = pd.read_csv(csv)
    df["retrieved_at"] = pd.to_datetime(df["retrieved_at"], utc=True)
    return upsert(
        conn,
        "wx.climate_indices",
        df[["index_name", "month", "value", "source_id", "source_url", "retrieved_at"]],
        ["index_name", "month"],
    )


def table_counts(conn: psycopg.Connection[Any]) -> dict[str, int]:
    tables = ["ops.data_sources", "geo.provinces", "geo.districts", "geo.locations", "ref.crops", "ref.seasons",
              "agri.crop_stats", "wx.climate_indices", "ops.pipeline_runs"]  # fmt: skip
    out = {}
    with conn.cursor() as cur:
        for t in tables:
            cur.execute(f"SELECT count(*) FROM {t}")
            row = cur.fetchone()
            out[t] = int(row[0]) if row else 0
    return out
