"""Provenance helpers (CLAUDE.md rule 2) and the allowed estimation method IDs (docs/02)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

import pandas as pd

ESTIMATION_METHODS = frozenset(
    {
        "grid_direct",
        "grid_bias_corrected",
        "station_gap_grid_fill",
        "ffill_price_short",
        "interp_price_linear",
        "market_ratio",
        "farmgate_discount",
        "ccpi_inflate",
        "component_update",
        "neighbour_zone",
        "yield_impute_model",
        "admin_disaggregate",
        "digitised_manual",
        "ecocrop_fallback",
        "llm_extracted_reviewed",
    }
)


@dataclass(frozen=True)
class Provenance:
    source_id: str
    source_url: str | None
    retrieved_at: datetime
    run_id: str | None = None
    is_estimated: bool = False
    estimation_method: str | None = None

    def __post_init__(self) -> None:
        if self.is_estimated and self.estimation_method not in ESTIMATION_METHODS:
            raise ValueError(f"estimated rows need a known estimation_method, got {self.estimation_method!r}")
        if not self.is_estimated and self.estimation_method not in (None, "grid_direct"):
            raise ValueError("estimation_method set on a non-estimated row")

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def stamp(df: pd.DataFrame, prov: Provenance) -> pd.DataFrame:
    """Return df with provenance columns appended."""
    out = df.copy()
    for k, v in prov.as_dict().items():
        out[k] = v
    return out


def now_utc() -> datetime:
    return datetime.now(UTC)
