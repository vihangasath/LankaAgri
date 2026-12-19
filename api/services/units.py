"""Unit normalisation for farmer reports. Internal: kg, acres, Rs/kg (docs/09 section 4).

Only conversion factors that are exact or verified are enabled. Bushel and bags need explicit, user-given factors.
"""

from __future__ import annotations

ACRE_PER_HA = 2.4710538146717
ACRE_PER_PERCH = 1 / 160  # 160 perches = 1 acre (exact)

# bushel of paddy: DCS convention is not yet confirmed (docs/02 C2 says "verify"), so it is NOT enabled by default.
PADDY_BUSHEL_KG_UNVERIFIED = 20.9


class UnitError(ValueError):
    pass


def area_to_acres(value: float, unit: str) -> float:
    if value <= 0:
        raise UnitError("area must be > 0")
    factors = {"acre": 1.0, "acres": 1.0, "ha": ACRE_PER_HA, "perch": ACRE_PER_PERCH, "perches": ACRE_PER_PERCH}
    if unit not in factors:
        raise UnitError(f"unknown area unit {unit!r}")
    return value * factors[unit]


def quantity_to_kg(value: float, unit: str, *, bag_kg: float | None = None, bushel_kg: float | None = None) -> float:
    if value < 0:
        raise UnitError("quantity must be >= 0")
    if unit == "kg":
        return value
    if unit == "t":
        return value * 1000
    if unit == "bag":
        if not bag_kg or bag_kg <= 0:
            raise UnitError("bag size (kg) is required for bags")
        return value * bag_kg
    if unit == "bushel":
        if not bushel_kg or bushel_kg <= 0:
            raise UnitError("bushel weight is not verified; the client must supply bushel_kg")
        return value * bushel_kg
    raise UnitError(f"unknown quantity unit {unit!r}")


def price_to_rs_per_kg(
    value: float, unit: str, *, bag_kg: float | None = None, bushel_kg: float | None = None
) -> float:
    if value <= 0:
        raise UnitError("price must be > 0")
    if unit == "kg":
        return value
    per_unit_kg = quantity_to_kg(1.0, unit, bag_kg=bag_kg, bushel_kg=bushel_kg)
    return value / per_unit_kg
