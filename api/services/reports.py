"""Farmer reports: input validation, consent gate, idempotent storage (docs/09). Privacy: DS/GN location only."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from api.services import units

# Plausibility ranges shown in docs/09. Only crops with a documented range are checked; others get an
# "unchecked" flag instead of an invented limit.
YIELD_KG_PER_ACRE: dict[str, tuple[float, float]] = {"paddy": (500.0, 3500.0)}
PRICE_BAND_VS_MARKET = (0.2, 5.0)
BUYER_TYPES = ("collector", "market", "mill", "paddy_marketing_board", "economic_centre", "direct", "other")


class ReportIn(BaseModel):
    report_id: uuid.UUID = Field(description="client-generated UUID: makes offline sync idempotent")
    farm_id: uuid.UUID
    season_id: str = Field(pattern=r"^\d{4}(-\d{2}-MAHA|-YALA)$")
    crop_id: str
    variety: str | None = Field(default=None, max_length=60)
    area: float | None = Field(default=None, gt=0)
    area_unit: Literal["acre", "ha", "perch"] = "acre"
    planting_date: date | None = None
    harvest_date: date | None = None
    quantity: float | None = Field(default=None, ge=0)
    quantity_unit: Literal["kg", "t", "bag", "bushel"] = "kg"
    sold_quantity: float | None = Field(default=None, ge=0)
    sale_price: float | None = Field(default=None, gt=0)
    price_unit: Literal["kg", "bag", "bushel"] = "kg"
    bag_kg: float | None = Field(default=None, gt=0)
    bushel_kg: float | None = Field(default=None, gt=0)
    buyer_type: str | None = None
    sale_date: date | None = None
    inputs: dict[str, float] | None = None

    @model_validator(mode="after")
    def _dates_and_buyer(self) -> ReportIn:
        if self.planting_date and self.harvest_date and self.harvest_date < self.planting_date:
            raise ValueError("harvest_date is before planting_date")
        if self.buyer_type is not None and self.buyer_type not in BUYER_TYPES:
            raise ValueError(f"buyer_type must be one of {BUYER_TYPES}")
        return self


class ConsentError(PermissionError):
    pass


def normalise(r: ReportIn, crop_ids: set[str]) -> dict[str, Any]:
    """Validated, unit-normalised row for app.farmer_reports + quality flags. Raises ValueError on bad input."""
    if r.crop_id not in crop_ids:
        raise ValueError(f"unknown crop {r.crop_id!r}")
    flags: list[str] = []
    try:
        area_acres = units.area_to_acres(r.area, r.area_unit) if r.area is not None else None
        qty = (
            units.quantity_to_kg(r.quantity, r.quantity_unit, bag_kg=r.bag_kg, bushel_kg=r.bushel_kg)
            if r.quantity is not None
            else None
        )
        sold = (
            units.quantity_to_kg(r.sold_quantity, r.quantity_unit, bag_kg=r.bag_kg, bushel_kg=r.bushel_kg)
            if r.sold_quantity is not None
            else None
        )
        price = (
            units.price_to_rs_per_kg(r.sale_price, r.price_unit, bag_kg=r.bag_kg, bushel_kg=r.bushel_kg)
            if r.sale_price is not None
            else None
        )
    except units.UnitError as exc:
        raise ValueError(str(exc)) from exc
    if sold is not None and qty is not None and sold > qty * 1.001:
        raise ValueError("sold quantity exceeds harvested quantity")
    if qty is not None and area_acres:
        rng = YIELD_KG_PER_ACRE.get(r.crop_id)
        if rng is None:
            flags.append("yield_unchecked")
        elif not rng[0] <= qty / area_acres <= rng[1]:
            flags.append("yield_out_of_range")
    if price is not None:
        flags.append("price_unchecked")  # no market reference loaded yet -> cannot apply the 0.2x-5x band
    return {
        "report_id": str(r.report_id), "farm_id": str(r.farm_id), "season_id": r.season_id, "crop_id": r.crop_id,
        "variety": r.variety, "area_acres": area_acres, "planting_date": r.planting_date,
        "harvest_date": r.harvest_date, "quantity_kg": qty, "sold_quantity_kg": sold,
        "sale_price_rs_per_kg": price, "buyer_type": r.buyer_type, "sale_date": r.sale_date,
        "quality_flags": flags,
        "status": "flagged" if "yield_out_of_range" in flags else "active",
    }  # fmt: skip


def has_consent(conn: Any, user_id: str, purpose: str = "farm_record") -> bool:
    """Latest consent row for the purpose must be granted and not withdrawn."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT granted AND withdrawn_at IS NULL FROM app.consents "
            "WHERE user_id = %s AND purpose = %s ORDER BY granted_at DESC, consent_id DESC LIMIT 1",
            (user_id, purpose),
        )
        row = cur.fetchone()
    return bool(row and row[0])


def create_report(conn: Any, user_id: str, r: ReportIn, crop_ids: set[str]) -> tuple[str, bool]:
    """Store a report for the user's own farm. Returns (report_id, created). Same report_id twice -> created=False."""
    if not has_consent(conn, user_id):
        raise ConsentError("farm_record consent required before any report is stored")
    row = normalise(r, crop_ids)
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM app.farms WHERE farm_id = %s AND user_id = %s", (row["farm_id"], user_id))
        if cur.fetchone() is None:
            raise PermissionError("farm does not belong to this user")
        cols = list(row)
        cur.execute(
            f"INSERT INTO app.farmer_reports (user_id, {', '.join(cols)}, entry_channel) "
            f"VALUES (%s, {', '.join(['%s'] * len(cols))}, 'app') "
            "ON CONFLICT (report_id) DO NOTHING RETURNING report_id",
            (user_id, *row.values()),
        )
        created = cur.fetchone() is not None
    return row["report_id"], created
