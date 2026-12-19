"""Rolling-origin evaluation (no random splits) + metrics + the L2 risk level (docs/05)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from ml.yield_risk.dataset import ALL_FEATURES, CORE_FEATURES

QUANTILES = (0.1, 0.5, 0.9)
MIN_TRAIN_ROWS = 60


@dataclass
class Metrics:
    n: int
    mae_kg_ha: float
    mape: float
    coverage_p10_p90: float | None
    bad_season_direction_acc: float | None


def metrics(actual: pd.Series, pred: pd.Series, lo: pd.Series | None = None, hi: pd.Series | None = None,
            anomaly_actual: pd.Series | None = None, anomaly_pred: pd.Series | None = None) -> Metrics:  # fmt: skip
    err = (actual - pred).abs()
    cov = float(((actual >= lo) & (actual <= hi)).mean()) if lo is not None and hi is not None else None
    acc = None
    if anomaly_actual is not None and anomaly_pred is not None:
        bad = anomaly_actual < -0.15
        if bad.sum() >= 3:
            acc = float((anomaly_pred[bad] < -0.05).mean())
    return Metrics(len(actual), float(err.mean()), float((err / actual).mean()), cov, acc)


def _fit_predict_ridge(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    tr = train.dropna(subset=CORE_FEATURES)
    sc = StandardScaler().fit(tr[CORE_FEATURES])
    m = Ridge(alpha=10.0).fit(sc.transform(tr[CORE_FEATURES]), tr["anomaly"])
    X = test[CORE_FEATURES].fillna(tr[CORE_FEATURES].median())  # test-time imputation with TRAIN medians
    return np.asarray(m.predict(sc.transform(X)))


def _fit_predict_quantile(train: pd.DataFrame, test: pd.DataFrame) -> dict[float, np.ndarray]:
    import lightgbm as lgb

    out = {}
    for q in QUANTILES:
        m = lgb.LGBMRegressor(
            objective="quantile", alpha=q, n_estimators=120, learning_rate=0.05, num_leaves=7,
            min_child_samples=15, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=0, verbose=-1,
        )  # fmt: skip
        m.fit(train[ALL_FEATURES], train["anomaly"])
        out[q] = np.asarray(m.predict(test[ALL_FEATURES]))
    return out


def rolling_origin(df: pd.DataFrame, n_test_seasons: int = 6) -> pd.DataFrame:
    """For each of the last n test seasons: train on strictly earlier seasons, predict that season.

    Rows must have anomaly + trend. Shock seasons are excluded from TRAINING (kept in test, flagged).
    Returns one row per test observation with B0 / B1 / candidate predictions in yield space.
    """
    d = df.dropna(subset=["anomaly", "trend"]).copy()
    test_seasons = sorted(d["start_date"].unique())[-n_test_seasons:]
    parts = []
    for ts in test_seasons:
        train = d[(d["start_date"] < ts) & ~d["is_shock"]]
        test = d[d["start_date"] == ts]
        if len(train) < MIN_TRAIN_ROWS or test.empty:
            continue
        res = test[["location_id", "season_id", "start_date", "yield_kg_ha", "trend", "anomaly", "is_shock"]].copy()
        res["n_train"] = len(train)
        res["b0"] = test["trend"]
        res["b1"] = test["trend"] * (1 + _fit_predict_ridge(train, test))
        qs = _fit_predict_quantile(train, test)
        stacked = np.sort(np.vstack([qs[q] for q in QUANTILES]), axis=0)  # sorted: avoids crossing quantiles
        for i, col in enumerate(("cand_p10", "cand_p50", "cand_p90")):
            res[col] = test["trend"].to_numpy() * (1 + stacked[i])
        parts.append(res)
    if not parts:
        raise ValueError("not enough training rows for any rolling-origin fold - too few labelled seasons")
    out: pd.DataFrame = pd.concat(parts, ignore_index=True)
    return out


def summarise(res: pd.DataFrame) -> dict[str, Metrics]:
    y = res["yield_kg_ha"]
    anom = res["anomaly"]
    return {
        "B0": metrics(y, res["b0"]),
        "B1": metrics(y, res["b1"], anomaly_actual=anom, anomaly_pred=res["b1"] / res["trend"] - 1),
        "candidate": metrics(
            y, res["cand_p50"], res["cand_p10"], res["cand_p90"], anom, res["cand_p50"] / res["trend"] - 1
        ),
    }


def risk_level(p_below_minus20: float) -> str:
    """docs/05: high if P(anomaly < -20 %) >= 0.30, medium if >= 0.15, else low."""
    return "high" if p_below_minus20 >= 0.30 else "medium" if p_below_minus20 >= 0.15 else "low"
