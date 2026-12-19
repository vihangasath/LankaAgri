"""Location table from the OCHA/HDX gazetteer (+ geometry for centroids). Task 1.1.

Spine keys are HDX P-codes: province LKA.001, district LKA.001.001, DS division LKA.001.001.001.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

PILOT_DISTRICTS = {"Anuradhapura", "Matale", "Badulla"}

_SI_SUFFIX = re.compile(r"\s+දිස්\S*$")  # source truncates the suffix at ~15 chars
_TA_SUFFIX = re.compile(r"\s+மா\S*$")
_SI_PROV = re.compile(r"\s*පළාත$")
_TA_PROV = re.compile(r"\s*மாகாணம்$")


def _clean(s: object, pattern: re.Pattern[str] | None = None) -> str | None:
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None
    out = str(s).strip()
    if pattern is not None:
        out = pattern.sub("", out).strip()
    return out or None


def read_gazetteer(xlsx: Path) -> dict[str, pd.DataFrame]:
    return {s: pd.read_excel(xlsx, sheet_name=s) for s in ("lka_admin1", "lka_admin2", "lka_admin3")}


def build_tables(sheets: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    a1, a2, a3 = sheets["lka_admin1"], sheets["lka_admin2"], sheets["lka_admin3"]
    provinces = pd.DataFrame(
        {
            "province_id": a1["adm1_pcode"],
            "name_en": a1["adm1_name"].map(_clean),
            "name_si": a1["adm1_name1"].map(lambda s: _clean(s, _SI_PROV)),
            "name_ta": a1["adm1_name2"].map(lambda s: _clean(s, _TA_PROV)),
        }
    )
    districts = pd.DataFrame(
        {
            "district_id": a2["adm2_pcode"],
            "province_id": a2["adm1_pcode"],
            "name_en": a2["adm2_name"].map(_clean),
            "name_si": a2["adm2_name1"].map(lambda s: _clean(s, _SI_SUFFIX)),
            "name_ta": a2["adm2_name2"].map(lambda s: _clean(s, _TA_SUFFIX)),
        }
    )
    districts["is_pilot"] = districts["name_en"].isin(PILOT_DISTRICTS)
    locations = pd.DataFrame(
        {
            "location_id": a3["adm3_pcode"],
            "district_id": a3["adm2_pcode"],
            "name_en": a3["adm3_name"].map(_clean),
            "name_si": a3["adm3_name1"].map(_clean),
            "name_ta": a3["adm3_name2"].map(_clean),
        }
    )
    locations = locations.merge(districts[["district_id", "is_pilot"]], on="district_id", how="left")
    return provinces, districts, locations


def validate(provinces: pd.DataFrame, districts: pd.DataFrame, locations: pd.DataFrame) -> None:
    """Counts must match the gazetteer; keys unique; every child has a parent (docs/03)."""
    problems = []
    if len(provinces) != 9:
        problems.append(f"expected 9 provinces, got {len(provinces)}")
    if len(districts) != 25:
        problems.append(f"expected 25 districts, got {len(districts)}")
    if not 300 <= len(locations) <= 400:
        problems.append(f"DS division count {len(locations)} outside plausible 300-400")
    for df, key in (
        (provinces, "province_id"),
        (districts, "district_id"),
        (locations, "location_id"),
    ):
        if df[key].duplicated().any():
            problems.append(f"duplicate {key}")
    if not set(districts["province_id"]) <= set(provinces["province_id"]):
        problems.append("district with unknown province")
    if not set(locations["district_id"]) <= set(districts["district_id"]):
        problems.append("DS division with unknown district")
    if locations["name_en"].isna().any():
        problems.append("DS division without English name")
    if problems:
        raise ValueError("; ".join(problems))


def attach_points(df: pd.DataFrame, gdb: Path, layer: str, pcode_col: str, key: str) -> pd.DataFrame:
    """Add lat/lon (a point guaranteed inside the polygon) and area_km2 from the geodatabase."""
    import geopandas as gpd

    g = gpd.read_file(gdb, layer=layer)
    g = g.to_crs(4326)
    area = g.to_crs(32644).geometry.area / 1e6  # UTM 44N; fine for area at island scale
    pts = g.geometry.representative_point()
    geo = pd.DataFrame({key: g[pcode_col], "lat": pts.y.round(5), "lon": pts.x.round(5), "area_km2": area.round(2)})
    out = df.merge(geo, on=key, how="left")
    if out["lat"].isna().any():
        raise ValueError(f"{int(out['lat'].isna().sum())} rows in {layer} without geometry")
    return out


def build_reference(raw_dir: Path, out_dir: Path) -> dict[str, int]:
    """Write reference/{provinces,districts,locations}.csv from the raw HDX files (idempotent)."""
    sheets = read_gazetteer(raw_dir / "lka_admin_boundaries.xlsx")
    provinces, districts, locs = build_tables(sheets)
    validate(provinces, districts, locs)
    gdb = raw_dir / "lka_admin_boundaries.gdb.zip"
    districts = attach_points(districts, gdb, "lka_admin2", "adm2_pcode", "district_id")
    locs = attach_points(locs, gdb, "lka_admin3", "adm3_pcode", "location_id")
    districts["pcode_verified"] = True
    out_dir.mkdir(parents=True, exist_ok=True)
    for df in (districts, locs):
        df["is_pilot"] = df["is_pilot"].map({True: "true", False: "false"})
    districts["pcode_verified"] = "true"
    provinces.to_csv(out_dir / "provinces.csv", index=False)
    districts.to_csv(out_dir / "districts.csv", index=False)
    locs.to_csv(out_dir / "locations.csv", index=False)
    return {"provinces": len(provinces), "districts": len(districts), "locations": len(locs)}
