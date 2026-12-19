"""Seasonal retraining entry point (docs/10): features -> labels -> rolling-origin evaluation -> promotion gate.

Run with `agri train-yield paddy`. Needs the 25-district weather history (`agri weather-history districts`)
and the DCS crop stats. Refuses (does not guess) when there is too little data. A failing candidate is recorded
as 'rejected' and the live model stays; nothing is promoted by hand.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

import pandas as pd
from agri_pipelines import config

from ml import registry
from ml.yield_risk import dataset, evaluate

MODEL_NAME = "yield_anomaly"


@dataclass
class TrainReport:
    crop_id: str
    n_districts: int
    n_rows: int
    metrics: dict[str, evaluate.Metrics]
    gate: registry.GateResult
    model_id: int | None


def _git_sha() -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None  # not a git repo yet


def build_table(crop_id: str, crop_stats: pd.DataFrame, oni: pd.DataFrame) -> pd.DataFrame:
    wdir = config.PROCESSED / "weather_daily_district"
    if not wdir.exists() or not list(wdir.glob("*.parquet")):
        raise FileNotFoundError("no district weather history: run `agri weather-history districts` first")
    table = dataset.weather_season_table(wdir, oni)
    stats = crop_stats[crop_stats["crop_id"] == crop_id]
    labelled = dataset.add_labels(table, stats)
    labelled = dataset.add_trend_target(labelled)
    return dataset.apply_shocks(labelled, config.REFERENCE / "shocks.csv")


def train(crop_id: str, conn: object | None = None, register_result: bool = False) -> TrainReport:
    stats = pd.read_csv(config.PROCESSED / "dcs_paddy" / "crop_stats.csv")  # only paddy has a loaded series today
    oni = pd.read_csv(config.PROCESSED / "enso_oni" / "oni.csv")
    df = build_table(crop_id, stats, oni)
    res = evaluate.rolling_origin(df)  # raises ValueError when there is too little history
    m = evaluate.summarise(res)
    gate = registry.promotion_gate(m["candidate"], m["B0"], m["B1"])
    model_id = None
    if register_result and conn is not None:
        model_id = registry.register(
            conn, MODEL_NAME, crop_id, pd.Timestamp.now().strftime("%Y%m%d"), dataset.ALL_FEATURES,
            m["candidate"], {"B0": m["B0"], "B1": m["B1"]}, sorted(df["season_id"].unique()), gate, _git_sha(),
        )  # fmt: skip
    return TrainReport(crop_id, df["location_id"].nunique(), len(df), m, gate, model_id)
