"""L4 economics (docs/05): Monte Carlo of revenue and profit. Ranges only, never a single number."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ACRE_IN_HA = 0.40468564224


@dataclass(frozen=True)
class Quantiles:
    p10: float
    p50: float
    p90: float


@dataclass(frozen=True)
class Economics:
    cost_rs_per_acre: float
    revenue: Quantiles
    profit: Quantiles
    breakeven_yield_kg_acre: float
    breakeven_price_rs_kg: float
    p_loss: float


def _fit_lognormal(q: Quantiles) -> tuple[float, float]:
    if not (0 < q.p10 <= q.p50 <= q.p90):
        raise ValueError("quantiles must satisfy 0 < p10 <= p50 <= p90")
    mu = float(np.log(q.p50))
    sigma = float((np.log(q.p90) - np.log(q.p10)) / (2 * 1.2815515655446004))
    return mu, sigma


def _q(x: np.ndarray) -> Quantiles:
    a = np.percentile(x, [10, 50, 90])
    return Quantiles(float(a[0]), float(a[1]), float(a[2]))


def simulate(
    cost_rs_per_acre: float,
    yield_kg_acre: Quantiles,
    farmgate_price_rs_kg: Quantiles,
    *,
    n: int = 10_000,
    seed: int = 0,
) -> Economics:
    """Independent lognormal yield and price fitted to their p10/p50/p90 (documented simplification)."""
    if cost_rs_per_acre <= 0:
        raise ValueError("cost must be > 0")
    rng = np.random.default_rng(seed)
    my, sy = _fit_lognormal(yield_kg_acre)
    mp, sp = _fit_lognormal(farmgate_price_rs_kg)
    y = rng.lognormal(my, sy, n)
    p = rng.lognormal(mp, sp, n)
    revenue = y * p
    profit = revenue - cost_rs_per_acre
    return Economics(
        cost_rs_per_acre=cost_rs_per_acre,
        revenue=_q(revenue),
        profit=_q(profit),
        breakeven_yield_kg_acre=cost_rs_per_acre / farmgate_price_rs_kg.p50,
        breakeven_price_rs_kg=cost_rs_per_acre / yield_kg_acre.p50,
        p_loss=float((profit < 0).mean()),
    )


def crowding_ratio(planned_ha: float, avg_actual_ha_5y: float) -> tuple[float, bool]:
    """Planned vs 5-year average extent; flag when > 1.15 (docs/05 L4 step 6)."""
    if avg_actual_ha_5y <= 0:
        raise ValueError("5-year average must be > 0")
    r = planned_ha / avg_actual_ha_5y
    return r, r > 1.15
