"""Pipeline run log. Written to data/interim/ops/pipeline_runs.jsonl (mirrors ops.pipeline_runs)."""

from __future__ import annotations

import json
import traceback
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

from agri_pipelines import config


@dataclass
class Run:
    source_id: str
    cadence: str | None = None
    run_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    started_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    finished_at: str | None = None
    status: str = "running"
    rows_in: int | None = None
    rows_out: int | None = None
    rows_estimated: int | None = None
    checks_failed: list[str] = field(default_factory=list)
    message: str | None = None


def _write(run: Run) -> None:
    path = config.INTERIM / "ops" / "pipeline_runs.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(asdict(run)) + "\n")


@contextmanager
def pipeline_run(source_id: str, cadence: str | None = None) -> Iterator[Run]:
    """A failed step is recorded and re-raised; downstream keeps serving the last good data (rule 18)."""
    run = Run(source_id, cadence)
    try:
        yield run
        run.status = "success"
    except Exception as exc:  # noqa: BLE001 - we must record every failure
        run.status = "failed"
        run.message = f"{type(exc).__name__}: {exc}"
        run.checks_failed.append(traceback.format_exc(limit=2))
        raise
    finally:
        run.finished_at = datetime.now(UTC).isoformat()
        _write(run)


def last_runs() -> list[dict[str, Any]]:
    path = config.INTERIM / "ops" / "pipeline_runs.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
