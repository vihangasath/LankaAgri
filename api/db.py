"""Database access for the API. One short-lived connection per request; fails closed with 503 when unavailable."""

from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import psycopg
from fastapi import HTTPException


def _url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql://agri:agri@localhost:5432/agri").replace(
        "postgresql+psycopg://", "postgresql://"
    )


def get_conn() -> Iterator[psycopg.Connection[Any]]:
    try:
        conn = psycopg.connect(_url(), connect_timeout=3)
    except psycopg.OperationalError:
        raise HTTPException(503, "database unavailable") from None
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
