"""Leakage-safe, direct multi-horizon SST forecasting with honest benchmarks.

No forecast is an observation. Model choice and interval width use an earlier
validation block; the later test block is used only to report performance.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import numpy as np
from numpy.typing import NDArray
from sklearn.ensemble import HistGradientBoostingRegressor
from sqlalchemy import select
from sqlalchemy.orm import Session
from threadpoolctl import threadpool_limits

from app.models import DataSource, Forecast, ForecastRun, MonitoringPoint, Observation
from app.services.job_manager import LeaseLostError
from app.services.ocean_data import SOURCE_CODE

LAG_DAYS = 14
MIN_HISTORY_DAYS = 270
ORIGIN_STEP_DAYS = 7
INTERVAL_LEVEL = 0.9
MODEL_PARAMETERS = {
    "learning_rate": 0.06,
    "max_iter": 100,
    "max_leaf_nodes": 7,
    "min_samples_leaf": 20,
    "l2_regularization": 2.0,
    "random_state": 42,
    "early_stopping": False,
}
MODEL_LABEL = "hist_gradient_boosting_delta"


@dataclass(frozen=True)
class OriginPrediction:
    origin_index: int
    target_index: int
    trained_target_max_index: int
    actual: float
    persistence: float
    model: float


@dataclass(frozen=True)
class PreparedHorizon:
    features: NDArray[np.float64]
    deltas: NDArray[np.float64]
    horizon: int

    def training_prefix(self, origin: int) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        # Row i represents forecast origin i + LAG_DAYS - 1. Its target may
        # enter training only when that target has been observed by `origin`.
        count = origin - self.horizon - LAG_DAYS + 2
        if count < 90 or count > len(self.deltas):
            raise ValueError("模型训练样本不足或训练标签超出已知历史")
        return self.features[:count], self.deltas[:count]


def contiguous_tail(days: Sequence[date], values: Sequence[float]) -> tuple[list[date], NDArray[np.float64]]:
    """Keep only the final unbroken daily segment; never silently fill gaps."""
    if len(days) != len(values) or not days:
        raise ValueError("海温序列为空或日期和值不匹配")
    if any(days[index] >= days[index + 1] for index in range(len(days) - 1)):
        raise ValueError("海温日期必须严格递增且无重复")
    array = np.asarray(values, dtype=float)
    if not np.all(np.isfinite(array)):
        raise ValueError("海温序列包含缺失或非有限值")
    tail_start = 0
    for index in range(1, len(days)):
        if days[index] - days[index - 1] != timedelta(days=1):
            tail_start = index
    return list(days[tail_start:]), array[tail_start:]


def features_at(
    values: NDArray[np.float64], days: Sequence[date], origin: int, horizon: int
) -> NDArray[np.float64]:
    """Features depend only on known history and the known future calendar."""
    if origin < LAG_DAYS - 1 or horizon not in (1, 2, 3):
        raise ValueError("特征至少需要 14 天历史且 horizon 为 1–3")
    history = values[origin - LAG_DAYS + 1 : origin + 1]
    target = days[origin] + timedelta(days=horizon)
    angle = 2 * math.pi * (target.timetuple().tm_yday - 1) / 365.2425
    return np.asarray(
        [
            *history[::-1],
            float(history[-1] - history[-2]),
            float(history[-1] - history[-4]),
            float(history[-1] - history[-8]),
            float(np.mean(history[-7:])),
            float(np.std(history[-7:])),
            float(np.mean(history)),
            math.sin(angle),
            math.cos(angle),
            math.sin(2 * angle),
            math.cos(2 * angle),
        ],
        dtype=float,
    )


def training_matrix(
    values: NDArray[np.float64], days: Sequence[date], *, origin: int, horizon: int
) -> tuple[NDArray[np.float64], NDArray[np.float64], int]:
    """Training label timestamps are at most the forecast origin (never later)."""
    indices = range(LAG_DAYS - 1, origin - horizon + 1)
    feature_rows = [features_at(values, days, index, horizon) for index in indices]
    labels = [float(values[index + horizon] - values[index]) for index in indices]
    if len(labels) < 90:
        raise ValueError("模型训练样本不足 90 条")
    return np.vstack(feature_rows), np.asarray(labels, dtype=float), origin


def prepare_horizon(values: NDArray[np.float64], days: Sequence[date], horizon: int) -> PreparedHorizon:
    start = LAG_DAYS - 1
    matrix = np.vstack([features_at(values, days, origin, horizon) for origin in range(start, len(values))])
    deltas = values[start + horizon :] - values[start:-horizon]
    return PreparedHorizon(matrix, deltas, horizon)


def _fit_predict(
    values: NDArray[np.float64],
    days: Sequence[date],
    origin: int,
    horizon: int,
    *,
    prepared: PreparedHorizon | None = None,
) -> tuple[float, int]:
    if prepared is None:
        x, y, last_label_index = training_matrix(values, days, origin=origin, horizon=horizon)
        prediction_feature = features_at(values, days, origin, horizon)
    else:
        x, y = prepared.training_prefix(origin)
        last_label_index = origin
        prediction_feature = prepared.features[origin - LAG_DAYS + 1]
    estimator = HistGradientBoostingRegressor(**MODEL_PARAMETERS)
    # A local interactive application must not occupy every logical CPU through OpenMP.
    with threadpool_limits(limits=1):
        estimator.fit(x, y)
        delta = float(estimator.predict(prediction_feature.reshape(1, -1))[0])
    return float(np.clip(values[origin] + delta, -3.0, 45.0)), last_label_index


def rolling_predictions(
    values: NDArray[np.float64],
    days: Sequence[date],
    *,
    horizon: int,
    first_origin: int,
    last_target_exclusive: int,
    step: int = ORIGIN_STEP_DAYS,
    prepared: PreparedHorizon | None = None,
) -> list[OriginPrediction]:
    predictions = []
    for origin in range(first_origin, last_target_exclusive - horizon, step):
        model, last_label_index = _fit_predict(values, days, origin, horizon, prepared=prepared)
        predictions.append(
            OriginPrediction(
                origin,
                origin + horizon,
                last_label_index,
                float(values[origin + horizon]),
                float(values[origin]),
                model,
            )
        )
    return predictions


def error_metrics(actual: Sequence[float], predicted: Sequence[float]) -> dict[str, float | int]:
    residuals = np.asarray(actual, dtype=float) - np.asarray(predicted, dtype=float)
    if len(residuals) == 0:
        raise ValueError("无回测样本，不能计算或虚构指标")
    return {
        "mae": round(float(np.mean(np.abs(residuals))), 6),
        "rmse": round(float(np.sqrt(np.mean(residuals**2))), 6),
        "n": len(residuals),
    }


def _higher_quantile(values: NDArray[np.float64], level: float) -> float:
    """Finite-sample split-conformal order statistic; no distributional guarantee."""
    rank = min(len(values), math.ceil((len(values) + 1) * level))
    return float(np.sort(values)[rank - 1])


def backtest_and_predict(
    days: Sequence[date], values: Sequence[float], *, horizon: int = 3
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    if horizon not in (1, 2, 3):
        raise ValueError("预测步长仅支持 1–3 天")
    clean_days, series = contiguous_tail(days, values)
    n = len(series)
    if n < MIN_HISTORY_DAYS:
        raise ValueError(f"最近连续日序列仅 {n} 天，至少需要 {MIN_HISTORY_DAYS} 天；缺测不会自动插值")
    # Fixed, chronological 60/20/20 split, with a target-date embargo at boundaries.
    train_end = int(n * 0.6)
    validation_end = int(n * 0.8)
    metrics: dict[str, Any] = {
        "protocol": "expanding-window weekly rolling origins; direct horizon-specific delta regression; model selection and intervals use validation only; target-date embargo at block boundaries",
        "split": {
            "train_start": clean_days[0].isoformat(),
            "train_end": clean_days[train_end - 1].isoformat(),
            "validation_start": clean_days[train_end].isoformat(),
            "validation_end": clean_days[validation_end - 1].isoformat(),
            "test_start": clean_days[validation_end].isoformat(),
            "test_end": clean_days[-1].isoformat(),
            "origin_step_days": ORIGIN_STEP_DAYS,
            "continuous_days": n,
            "discarded_days_before_last_gap": len(days) - n,
            "training_label_rule": "target_date <= forecast_origin_date; refit at every origin",
        },
        "interval_level": INTERVAL_LEVEL,
        "interval_method": "symmetric absolute validation forecast residual order statistic; calibrated before test; empirical coverage only, temporal dependence prevents exchangeability guarantee",
        "unit": "degree_C",
        "per_horizon": {},
        "last_data_date": clean_days[-1].isoformat(),
        "data_age_days": (datetime.now(UTC).date() - clean_days[-1]).days,
        "limitations": "历史数据驱动的网格海温统计外推，无动力海洋模型；历史采样海域不代表全部海域；测试区间覆盖率可能低于名义值；预测相对最后资料日而非当前日期。",
    }
    outputs = []
    selected_models = []
    for step in range(1, horizon + 1):
        prepared = prepare_horizon(series, clean_days, step)
        validation = rolling_predictions(
            series,
            clean_days,
            horizon=step,
            first_origin=train_end - 1,
            last_target_exclusive=validation_end,
            prepared=prepared,
        )
        test = rolling_predictions(
            series,
            clean_days,
            horizon=step,
            first_origin=validation_end - 1,
            last_target_exclusive=n,
            prepared=prepared,
        )
        validation_actual, test_actual = [row.actual for row in validation], [row.actual for row in test]
        validation_scores = {
            name: error_metrics(validation_actual, [getattr(row, name) for row in validation])
            for name in ("persistence", "model")
        }
        selected = (
            "model"
            if validation_scores["model"]["mae"] < validation_scores["persistence"]["mae"]
            else "persistence"
        )
        selected_models.append(MODEL_LABEL if selected == "model" else "persistence")
        calibration_errors = np.abs(
            np.asarray(validation_actual) - np.asarray([getattr(row, selected) for row in validation])
        )
        width = _higher_quantile(calibration_errors, INTERVAL_LEVEL)
        test_prediction = np.asarray([getattr(row, selected) for row in test])
        coverage = float(np.mean(np.abs(np.asarray(test_actual) - test_prediction) <= width))
        test_scores = {
            name: error_metrics(test_actual, [getattr(row, name) for row in test])
            for name in ("persistence", "model")
        }
        test_scores["selected"] = error_metrics(test_actual, test_prediction)
        baseline_mae = float(test_scores["persistence"]["mae"])
        skill = None if baseline_mae == 0 else 1 - float(test_scores["selected"]["mae"]) / baseline_mae
        metrics["per_horizon"][str(step)] = {
            "selected_model": selected_models[-1],
            "selection_basis": "lower validation MAE; ties choose persistence",
            "validation": validation_scores,
            "test": test_scores,
            "test_mae_skill_vs_persistence": None if skill is None else round(skill, 6),
            "interval_half_width": round(width, 6),
            "test_interval_coverage": round(coverage, 6),
            "validation_origin_count": len(validation),
            "test_origin_count": len(test),
            "test_origin_first": clean_days[test[0].origin_index].isoformat(),
            "test_origin_last": clean_days[test[-1].origin_index].isoformat(),
        }
        predicted = (
            float(series[-1])
            if selected == "persistence"
            else _fit_predict(series, clean_days, n - 1, step, prepared=prepared)[0]
        )
        outputs.append(
            {
                "target_date": (clean_days[-1] + timedelta(days=step)).isoformat(),
                "horizon": step,
                "predicted_sst": round(predicted, 4),
                "lower_bound": round(predicted - width, 4),
                "upper_bound": round(predicted + width, 4),
            }
        )
    # Simple aggregate is explicitly unweighted across equally reported horizons.
    metrics["baseline_mae"] = round(
        float(
            np.mean(
                [metrics["per_horizon"][str(h)]["test"]["persistence"]["mae"] for h in range(1, horizon + 1)]
            )
        ),
        6,
    )
    metrics["model_mae"] = round(
        float(
            np.mean([metrics["per_horizon"][str(h)]["test"]["model"]["mae"] for h in range(1, horizon + 1)])
        ),
        6,
    )
    metrics["selected_mae"] = round(
        float(
            np.mean(
                [metrics["per_horizon"][str(h)]["test"]["selected"]["mae"] for h in range(1, horizon + 1)]
            )
        ),
        6,
    )
    parameters = {
        "candidate_model": MODEL_LABEL,
        "candidate_parameters": MODEL_PARAMETERS,
        "lag_days": LAG_DAYS,
        "selected_models_by_horizon": selected_models,
        "fit_target": "SST(origin+h) - SST(origin)",
        "random_seed": 42,
        "feature_names": [f"sst_lag_{i}" for i in range(LAG_DAYS)]
        + [
            "delta_1",
            "delta_3",
            "delta_7",
            "mean_7",
            "std_7",
            "mean_14",
            "target_doy_sin",
            "target_doy_cos",
            "target_doy_sin2",
            "target_doy_cos2",
        ],
    }
    return metrics, outputs, parameters


def run_forecast(
    session: Session,
    *,
    point_id: int,
    horizon: int = 3,
    run_id: int | None = None,
    lease_check: Callable[[], None] | None = None,
) -> dict[str, Any]:
    if horizon not in (1, 2, 3):
        raise ValueError("预测步长仅支持 1–3 天")
    point = session.get(MonitoringPoint, point_id)
    if point is None or not point.is_active:
        raise ValueError("网格不存在或已停用")
    if run_id is None:
        run = ForecastRun(point_id=point_id, horizon=horizon, model_name="pending", status="running")
        session.add(run)
    else:
        run = session.get(ForecastRun, run_id, with_for_update=True)
        if run is None:
            raise ValueError("预测运行不存在")
        if run.point_id != point_id or run.horizon != horizon:
            raise ValueError("预测运行与请求的网格或步长不一致")
        if run.status not in ("pending", "running"):
            raise ValueError("只能执行 pending 或 running 状态的预测运行")
        run.model_name, run.status = "pending", "running"
        run.error_message, run.finished_at = None, None
    session.commit()
    run_id = run.id
    try:
        rows = session.execute(
            select(Observation.observed_on, Observation.sst)
            .join(DataSource, Observation.source_id == DataSource.id)
            .where(
                Observation.point_id == point_id,
                DataSource.code == SOURCE_CODE,
            )
            .order_by(Observation.observed_on)
        ).all()
        metrics, predictions, parameters = backtest_and_predict(
            [row.observed_on for row in rows], [row.sst for row in rows], horizon=horizon
        )
        run = session.get(ForecastRun, run_id)
        assert run is not None
        names = parameters["selected_models_by_horizon"]
        run.model_name = names[0] if len(set(names)) == 1 else "horizon_selected_persistence_hgb"
        run.status, run.metrics, run.parameters = "completed", metrics, parameters
        run.trained_until, run.finished_at = rows[-1].observed_on, datetime.now(UTC)
        session.flush()  # Forecast constraint trigger reads the run's trained_until.
        for prediction in predictions:
            session.add(
                Forecast(
                    run_id=run_id,
                    point_id=point_id,
                    target_date=date.fromisoformat(prediction["target_date"]),
                    **{key: value for key, value in prediction.items() if key != "target_date"},
                )
            )
        if lease_check is not None:
            lease_check()
        session.commit()
        return {
            "run_id": run_id,
            "status": "completed",
            "model_name": run.model_name,
            "point_id": point_id,
            "trained_until": rows[-1].observed_on.isoformat(),
            "metrics": metrics,
            "forecasts": predictions,
        }
    except Exception as exc:
        session.rollback()
        if isinstance(exc, LeaseLostError):
            raise
        run = session.get(ForecastRun, run_id)
        if run is not None:
            run.status, run.error_message, run.finished_at = "failed", str(exc)[:2000], datetime.now(UTC)
            session.commit()
        raise
