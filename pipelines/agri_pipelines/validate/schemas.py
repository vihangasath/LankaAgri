"""pandera schemas (docs/03 section 4). A failed check raises and stops the step."""

from __future__ import annotations

import pandera.pandas as pa

weather_daily = pa.DataFrameSchema(
    {
        "date": pa.Column(object, nullable=False),
        "rain_mm": pa.Column(float, pa.Check.in_range(0, 1000), nullable=True),
        "tmax_c": pa.Column(float, pa.Check.in_range(5, 50), nullable=True),
        "tmin_c": pa.Column(float, pa.Check.in_range(-5, 40), nullable=True),
        "rh_mean_pct": pa.Column(float, pa.Check.in_range(0, 100), nullable=True),
        "et0_mm": pa.Column(float, pa.Check.in_range(0, 15), nullable=True),
        "srad_mj_m2": pa.Column(float, pa.Check.in_range(0, 40), nullable=True),
        "wind_max_ms": pa.Column(float, pa.Check.in_range(0, 60), nullable=True),
    },
    checks=[
        pa.Check(lambda df: df["date"].is_unique, error="duplicate dates"),
        pa.Check(
            lambda df: (df["tmax_c"].dropna() >= df["tmin_c"].reindex(df["tmax_c"].dropna().index)).all(),
            error="tmax < tmin",
        ),
    ],
    strict=False,
)

climate_index = pa.DataFrameSchema(
    {
        "index_name": pa.Column(str, pa.Check.isin(["oni", "iod"])),
        "month": pa.Column(object),
        "value": pa.Column(float, pa.Check.in_range(-5, 5)),
    },
    checks=pa.Check(lambda df: not df.duplicated(["index_name", "month"]).any(), error="duplicate index month"),
    strict=False,
)

crop_stats = pa.DataFrameSchema(
    {
        "district_id": pa.Column(str),
        "season_id": pa.Column(str, pa.Check.str_matches(r"^\d{4}(-\d{2}-MAHA|-YALA)$")),
        "crop_id": pa.Column(str),
        "irrigation_type": pa.Column(str, pa.Check.isin(["major", "minor", "rainfed", "all"])),
        "sown_ha": pa.Column(float, pa.Check.ge(0), nullable=True),
        "harvested_ha": pa.Column(float, pa.Check.ge(0), nullable=True),
        "yield_kg_ha": pa.Column(float, pa.Check.gt(0), nullable=True),
        "production_t": pa.Column(float, pa.Check.ge(0), nullable=True),
        "is_estimated": pa.Column(bool),
    },
    checks=[
        pa.Check(
            lambda df: (df["harvested_ha"].fillna(0) <= df["sown_ha"].fillna(float("inf")) * 1.001).all(),
            error="harvested > sown",
        ),
        pa.Check(
            lambda df: not df.duplicated(["district_id", "season_id", "crop_id", "irrigation_type"]).any(),
            error="duplicate natural key",
        ),
    ],
    strict=False,
)

prices_daily = pa.DataFrameSchema(
    {
        "market_id": pa.Column(str),
        "commodity_id": pa.Column(str),
        "date": pa.Column(object),
        "price_type": pa.Column(str, pa.Check.isin(["wholesale", "retail", "producer"])),
        "price_rs_per_kg": pa.Column(float, pa.Check.gt(0)),
    },
    checks=pa.Check(
        lambda df: not df.duplicated(["market_id", "commodity_id", "date", "price_type"]).any(),
        error="duplicate natural key",
    ),
    strict=False,
)
