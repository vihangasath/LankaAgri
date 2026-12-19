"""Model registry + promotion gate (docs/05, docs/10). Pure gate logic + DB status handling."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from ml.yield_risk.evaluate import Metrics

COVERAGE_RANGE = (0.70, 0.90)
MAE_TOLERANCE = 1.02
PSI_LIMIT = 0.25


@dataclass
class GateResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)


def promotion_gate(
    cand: Metrics, b0: Metrics, b1: Metrics, live: Metrics | None = None, *, validation_ok: bool = True,
    max_psi: float | None = None,
) -> GateResult:  # fmt: skip
    """All conditions must hold (docs/10 step 5). Returns the list of failed conditions as reasons."""
    why: list[str] = []
    if cand.mae_kg_ha >= b0.mae_kg_ha:
        why.append(f"does not beat B0 (MAE {cand.mae_kg_ha:.0f} vs {b0.mae_kg_ha:.0f})")
    if cand.mae_kg_ha >= b1.mae_kg_ha:
        why.append(f"does not beat B1 (MAE {cand.mae_kg_ha:.0f} vs {b1.mae_kg_ha:.0f})")
    if cand.coverage_p10_p90 is None or not COVERAGE_RANGE[0] <= cand.coverage_p10_p90 <= COVERAGE_RANGE[1]:
        why.append(f"p10-p90 coverage {cand.coverage_p10_p90} outside {COVERAGE_RANGE}")
    if live is not None and cand.mae_kg_ha > live.mae_kg_ha * MAE_TOLERANCE:
        why.append("worse than the live model by more than 2 %")
    if not validation_ok:
        why.append("data validation failed")
    if max_psi is not None and max_psi >= PSI_LIMIT:
        why.append(f"feature drift PSI {max_psi:.2f} >= {PSI_LIMIT}")
    return GateResult(not why, why)


def register(
    conn: Any,
    name: str,
    crop_id: str | None,
    version: str,
    features: list[str],
    cand: Metrics,
    baselines: dict[str, Metrics],
    train_seasons: list[str],
    gate: GateResult,
    git_sha: str | None = None,
) -> int:
    """Write ml.models; a passing candidate retires the previous live model of the same name+crop and goes live."""
    status = "live" if gate.passed else "rejected"
    with conn.cursor() as cur:
        if gate.passed:
            cur.execute(
                "UPDATE ml.models SET status = 'retired' "
                "WHERE name = %s AND crop_id IS NOT DISTINCT FROM %s AND status = 'live'",
                (name, crop_id),
            )
        cur.execute(
            "INSERT INTO ml.models (name, version, crop_id, trained_at, train_seasons, features, metrics, "
            "baseline_metrics, status, git_sha, notes) "
            "VALUES (%s, %s, %s, now(), %s, %s, %s, %s, %s, %s, %s) RETURNING model_id",
            (
                name, version, crop_id, train_seasons, features, json.dumps(cand.__dict__),
                json.dumps({k: v.__dict__ for k, v in baselines.items()}), status, git_sha,
                "; ".join(gate.reasons) or None,
            ),
        )  # fmt: skip
        row = cur.fetchone()
    assert row is not None
    return int(row[0])


def rollback(conn: Any, name: str, crop_id: str | None) -> int | None:
    """Restore the most recently retired model to live (the current live one becomes retired). Returns model_id."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT model_id FROM ml.models WHERE name = %s AND crop_id IS NOT DISTINCT FROM %s "
            "AND status = 'retired' ORDER BY trained_at DESC LIMIT 1",
            (name, crop_id),
        )  # fmt: skip
        prev = cur.fetchone()
        if prev is None:
            return None
        cur.execute(
            "UPDATE ml.models SET status = 'retired' "
            "WHERE name = %s AND crop_id IS NOT DISTINCT FROM %s AND status = 'live'",
            (name, crop_id),
        )
        cur.execute("UPDATE ml.models SET status = 'live' WHERE model_id = %s", (prev[0],))
    return int(prev[0])


def psi(expected: Any, actual: Any, bins: int = 10) -> float:
    """Population stability index between two samples (drift check before promotion)."""
    import numpy as np

    e, a = np.asarray(expected, dtype=float), np.asarray(actual, dtype=float)
    e, a = e[~np.isnan(e)], a[~np.isnan(a)]
    edges = np.unique(np.quantile(e, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    ce = np.histogram(e, edges)[0] / len(e)
    ca = np.histogram(np.clip(a, edges[0], edges[-1]), edges)[0] / len(a)
    ce, ca = np.clip(ce, 1e-4, None), np.clip(ca, 1e-4, None)
    return float(np.sum((ca - ce) * np.log(ca / ce)))
