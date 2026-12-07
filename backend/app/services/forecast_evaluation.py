"""Parallel, resumable full-grid forecast evaluation.

The numeric contract deliberately delegates every cell to the already
validated ``backtest_and_predict`` function. Process workers receive only
plain Python data and never create database connections.
"""

from __future__ import annotations

import hashlib
import os
import statistics
import struct
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.models import (
    DataSource,
    Forecast,
    ForecastCellMetric,
    ForecastEvalRun,
    ForecastRun,
    MonitoringPoint,
    Observation,
    WorkerJob,
    WorkerJobItem,
)
from app.services.forecasting import backtest_and_predict
from app.services.job_manager import LeaseLostError
from app.services.ocean_data import SOURCE_CODE

ORIGIN_STEP_DAYS = 7
MAX_WORKERS = 4


@dataclass(frozen=True)
class CellInput:
    point_id: int
    days: list[date]
    values: list[float]
    horizon: int


def _snapshot_digest(cells: Iterable[CellInput]) -> str:
    digest = hashlib.sha256()
    for cell in sorted(cells, key=lambda item: item.point_id):
        digest.update(f"{cell.point_id}:".encode())
        for day, value in zip(cell.days, cell.values, strict=True):
            digest.update(day.isoformat().encode())
            digest.update(b"|")
            digest.update(struct.pack("!d", float(value)))
            digest.update(b";")
    return digest.hexdigest()


def _cell_payload(cell: CellInput) -> dict[str, Any]:
    metrics, outputs, parameters = backtest_and_predict(
        cell.days,
        cell.values,
        horizon=cell.horizon,
    )
    selected_models = parameters.get("selected_models_by_horizon") or []
    completed_tests = [
        int(metrics["per_horizon"][str(horizon)]["test_origin_count"])
        for horizon in range(1, cell.horizon + 1)
    ]
    selected = float(metrics["selected_mae"])
    baseline = float(metrics["baseline_mae"])
    skill = None if baseline == 0 else round(1 - selected / baseline, 6)
    return {
        "point_id": cell.point_id,
        "status": "completed",
        "selected_model": (
            selected_models[0]
            if len(set(selected_models)) == 1
            else "horizon_selected_persistence_hgb"
        ),
        "trained_until": metrics.get("last_data_date"),
        "test_origin_count": sum(completed_tests),
        "selected_mae": selected,
        "baseline_mae": baseline,
        "model_mae": float(metrics["model_mae"]),
        "skill": skill,
        "metrics": metrics,
        "parameters": parameters,
        "forecasts": outputs,
        "error_message": None,
    }


def evaluate_cell(cell: CellInput) -> dict[str, Any]:
    """Process-safe cell entry point. Never opens a database connection."""
    try:
        return _cell_payload(cell)
    except Exception as exc:  # A single bad cell must not hide other cells' results.
        return {
            "point_id": cell.point_id,
            "status": "failed",
            "selected_model": None,
            "trained_until": None,
            "test_origin_count": 0,
            "selected_mae": None,
            "baseline_mae": None,
            "model_mae": None,
            "skill": None,
            "metrics": {},
            "parameters": {},
            "forecasts": [],
            "error_message": str(exc)[:2000],
        }


def _load_cells(
    session: Session,
    horizon: int,
    *,
    point_ids: list[int],
    cutoff: date,
) -> list[CellInput]:
    if not point_ids:
        return []
    rows = session.execute(
        select(Observation.point_id, Observation.observed_on, Observation.sst)
        .join(DataSource, Observation.source_id == DataSource.id)
        .where(
            Observation.point_id.in_(point_ids),
            DataSource.code == SOURCE_CODE,
            Observation.observed_on <= cutoff,
        )
        .order_by(Observation.point_id, Observation.observed_on)
    ).all()
    grouped: dict[int, tuple[list[date], list[float]]] = {
        point_id: ([], []) for point_id in point_ids
    }
    for point_id, observed_on, sst in rows:
        days, values = grouped[point_id]
        days.append(observed_on)
        values.append(float(sst))
    return [
        CellInput(point_id, days, values, horizon)
        for point_id in point_ids
        for days, values in [grouped[point_id]]
    ]


def _snapshot_cells(
    session: Session,
    horizon: int,
    parameters: dict[str, Any],
) -> tuple[list[CellInput], dict[str, Any]]:
    point_ids = parameters.get("point_ids")
    cutoff_value = parameters.get("data_cutoff")
    if isinstance(point_ids, list) and cutoff_value:
        frozen_ids = [int(point_id) for point_id in point_ids]
        cutoff = date.fromisoformat(str(cutoff_value))
        cells = _load_cells(
            session,
            horizon,
            point_ids=frozen_ids,
            cutoff=cutoff,
        )
        count = sum(len(cell.values) for cell in cells)
        sst_sum = round(sum(sum(cell.values) for cell in cells), 6)
        expected_digest = parameters.get("snapshot_sha256")
        digest_matches = (
            not expected_digest or _snapshot_digest(cells) == expected_digest
        )
        if not digest_matches or (
            count != int(parameters.get("observation_count", -1))
            or sst_sum != float(parameters.get("sst_sum", -1))
        ):
            raise RuntimeError(
                "全海域回测冻结的数据快照已变化，请重新发起运行而不是混合续跑"
            )
        return cells, parameters

    frozen_ids = session.execute(
        select(MonitoringPoint.id)
        .where(
            MonitoringPoint.kind == "analysis_cell",
            MonitoringPoint.is_active.is_(True),
        )
        .order_by(MonitoringPoint.id)
    ).scalars().all()
    if not frozen_ids:
        raise ValueError("没有可回测的活动分析网格")
    cutoff = session.scalar(
        select(func.max(Observation.observed_on))
        .join(DataSource, Observation.source_id == DataSource.id)
        .where(
            Observation.point_id.in_(frozen_ids),
            DataSource.code == SOURCE_CODE,
        )
    )
    if cutoff is None:
        raise ValueError("活动分析网格没有可回测的历史观测")
    cells = _load_cells(
        session,
        horizon,
        point_ids=list(frozen_ids),
        cutoff=cutoff,
    )
    snapshot = {
        "snapshot_version": 1,
        "point_ids": [int(point_id) for point_id in frozen_ids],
        "data_cutoff": cutoff.isoformat(),
        "observation_count": sum(len(cell.values) for cell in cells),
        "sst_sum": round(sum(sum(cell.values) for cell in cells), 6),
        "snapshot_sha256": _snapshot_digest(cells),
        "source_code": SOURCE_CODE,
    }
    return cells, snapshot


def _fence_job(session: Session, *, job_id: int | None, worker_id: str | None) -> None:
    if job_id is None:
        return
    if not worker_id:
        raise ValueError("执行全海域回测必须提供worker标识")
    result = session.execute(
        update(WorkerJob)
        .where(
            WorkerJob.id == job_id,
            WorkerJob.status == "running",
            WorkerJob.lease_owner == worker_id,
            WorkerJob.lease_expires_at > datetime.now(UTC),
        )
        .values(heartbeat_at=datetime.now(UTC))
    )
    if result.rowcount != 1:
        raise LeaseLostError("worker租约已失效，旧执行者停止写入")


def _refresh_progress(session: Session, eval_run_id: int) -> tuple[int, int]:
    session.flush()
    counts = dict(
        session.execute(
            select(ForecastCellMetric.status, func.count())
            .where(ForecastCellMetric.eval_run_id == eval_run_id)
            .group_by(ForecastCellMetric.status)
        ).all()
    )
    completed = int(counts.get("completed", 0))
    failed = int(counts.get("failed", 0))
    eval_run = session.get(ForecastEvalRun, eval_run_id)
    if eval_run is None:
        raise ValueError("全海域回测运行不存在")
    eval_run.completed_points = completed
    eval_run.failed_points = failed
    return completed, failed


def _upsert_cell(
    session: Session,
    *,
    eval_run_id: int,
    job_id: int | None,
    horizon: int,
    result: dict[str, Any],
    item: WorkerJobItem | None,
) -> ForecastCellMetric:
    metric = session.scalar(
        select(ForecastCellMetric).where(
            ForecastCellMetric.eval_run_id == eval_run_id,
            ForecastCellMetric.point_id == result["point_id"],
        )
    )
    if metric is None:
        metric = ForecastCellMetric(
            eval_run_id=eval_run_id,
            point_id=result["point_id"],
        )
        session.add(metric)
    metric.status = result["status"]
    metric.selected_model = result.get("selected_model")
    metric.trained_until = (
        date.fromisoformat(result["trained_until"])
        if result.get("trained_until")
        else None
    )
    metric.test_origin_count = int(result.get("test_origin_count") or 0)
    metric.selected_mae = result.get("selected_mae")
    metric.baseline_mae = result.get("baseline_mae")
    metric.model_mae = result.get("model_mae")
    metric.skill = result.get("skill")
    metric.metrics = result.get("metrics") or {}
    metric.error_message = result.get("error_message")
    if result["status"] == "completed":
        forecast_run = session.scalar(
            select(ForecastRun)
            .where(
                ForecastRun.eval_run_id == eval_run_id,
                ForecastRun.point_id == result["point_id"],
            )
            .limit(1)
        )
        if forecast_run is None:
            forecast_run = ForecastRun(
                job_id=job_id,
                eval_run_id=eval_run_id,
                point_id=result["point_id"],
                horizon=horizon,
            )
            session.add(forecast_run)
        forecast_run.model_name = result["selected_model"]
        forecast_run.status = "completed"
        forecast_run.trained_until = metric.trained_until
        forecast_run.metrics = result.get("metrics") or {}
        forecast_run.parameters = result.get("parameters") or {}
        forecast_run.error_message = None
        forecast_run.finished_at = datetime.now(UTC)
        session.flush()
        session.execute(delete(Forecast).where(Forecast.run_id == forecast_run.id))
        for output in result.get("forecasts") or []:
            forecast_run_id = forecast_run.id
            session.add(
                Forecast(
                    run_id=forecast_run_id,
                    point_id=result["point_id"],
                    target_date=date.fromisoformat(output["target_date"]),
                    horizon=int(output["horizon"]),
                    predicted_sst=float(output["predicted_sst"]),
                    lower_bound=output.get("lower_bound"),
                    upper_bound=output.get("upper_bound"),
                )
            )
    if item is not None:
        item.status = result["status"]
        item.started_at = item.started_at or datetime.now(UTC)
        item.finished_at = datetime.now(UTC)
        item.error_message = result.get("error_message")
    return metric


def _aggregate(
    results: Iterable[ForecastCellMetric],
    horizon: int,
    requested_points: int,
) -> dict[str, Any]:
    completed = [row for row in results if row.status == "completed"]
    failed = [row for row in results if row.status == "failed"]
    selected = [row.selected_mae for row in completed if row.selected_mae is not None]
    baseline = [
        row.baseline_mae for row in completed if row.baseline_mae is not None
    ]
    model = [row.model_mae for row in completed if row.model_mae is not None]
    skills = [row.skill for row in completed if row.skill is not None]

    def mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 6) if values else None

    return {
        "horizon": horizon,
        "unit": "degree_C",
        "requested_points": requested_points,
        "completed_points": len(completed),
        "failed_points": len(failed),
        "selected_mae_mean": mean(selected),
        "selected_mae_median": (
            round(float(statistics.median(selected)), 6) if selected else None
        ),
        "baseline_mae_mean": mean(baseline),
        "model_mae_mean": mean(model),
        "skill_mean": mean(skills),
        "beats_baseline_rate": (
            round(
                sum(
                    row.selected_mae < row.baseline_mae
                    for row in completed
                    if row.selected_mae is not None and row.baseline_mae is not None
                )
                / sum(
                    row.selected_mae is not None and row.baseline_mae is not None
                    for row in completed
                ),
                6,
            )
            if any(
                row.selected_mae is not None and row.baseline_mae is not None
                for row in completed
            )
            else None
        ),
        "selected_mae_min": round(min(selected), 6) if selected else None,
        "selected_mae_max": round(max(selected), 6) if selected else None,
        "aggregation": "unweighted mean across cells with completed evaluation; not an area-weighted ocean mean",
        "origin_step_days": ORIGIN_STEP_DAYS,
    }


def run_forecast_evaluation(
    session: Session,
    *,
    eval_run_id: int,
    worker_id: str | None = None,
    max_workers: int | None = None,
    cell_runner: Callable[[CellInput], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate a frozen cell snapshot, committing each result so retries resume."""
    started = time.perf_counter()
    eval_run = session.get(ForecastEvalRun, eval_run_id, with_for_update=True)
    if eval_run is None:
        raise ValueError("全海域回测运行不存在")
    if eval_run.status not in ("pending", "running"):
        raise ValueError("只能执行 pending 或 running 状态的全海域回测")
    try:
        _fence_job(session, job_id=eval_run.job_id, worker_id=worker_id)
        cells, snapshot = _snapshot_cells(
            session,
            eval_run.horizon,
            dict(eval_run.parameters or {}),
        )
        point_ids = [int(point_id) for point_id in snapshot["point_ids"]]
        eval_run.status = "running"
        eval_run.error_message = None
        eval_run.finished_at = None
        eval_run.parameters = snapshot
        eval_run.requested_points = len(point_ids)
        existing = {
            row.point_id: row
            for row in session.scalars(
                select(ForecastCellMetric).where(
                    ForecastCellMetric.eval_run_id == eval_run_id,
                    ForecastCellMetric.point_id.in_(point_ids),
                )
            )
        }
        for cell in cells:
            metric = existing.get(cell.point_id)
            if metric is None:
                metric = ForecastCellMetric(
                    eval_run_id=eval_run_id,
                    point_id=cell.point_id,
                )
                session.add(metric)
                existing[cell.point_id] = metric
            if metric.status != "completed":
                metric.status = "pending"
                metric.error_message = None
        if eval_run.job_id is not None:
            for cell in cells:
                item = session.scalar(
                    select(WorkerJobItem).where(
                        WorkerJobItem.job_id == eval_run.job_id,
                        WorkerJobItem.item_key == str(cell.point_id),
                    )
                )
                if item is None:
                    session.add(
                        WorkerJobItem(
                            job_id=eval_run.job_id,
                            item_key=str(cell.point_id),
                            status="queued",
                        )
                    )
                elif item.status != "completed":
                    item.status = "queued"
                    item.error_message = None
        _refresh_progress(session, eval_run_id)
        session.commit()
        pending = [
            cell for cell in cells if existing[cell.point_id].status != "completed"
        ]
        workers = max_workers or min(
            max(1, (os.cpu_count() or 2) - 1),
            MAX_WORKERS,
        )
        if len(pending) <= 1 or workers <= 1 or cell_runner is not None:
            effective_workers = 1
            for cell in pending:
                result = (cell_runner or evaluate_cell)(cell)
                _fence_job(session, job_id=eval_run.job_id, worker_id=worker_id)
                metric = _upsert_cell(
                    session,
                    eval_run_id=eval_run_id,
                    job_id=eval_run.job_id,
                    horizon=eval_run.horizon,
                    result=result,
                    item=session.scalar(
                        select(WorkerJobItem).where(
                            WorkerJobItem.job_id == eval_run.job_id,
                            WorkerJobItem.item_key == str(cell.point_id),
                        )
                    )
                    if eval_run.job_id is not None
                    else None,
                )
                existing[cell.point_id] = metric
                _refresh_progress(session, eval_run_id)
                session.commit()
        elif pending:
            effective_workers = min(workers, len(pending))
            with ProcessPoolExecutor(max_workers=effective_workers) as pool:
                futures = {pool.submit(evaluate_cell, cell): cell for cell in pending}
                for future in as_completed(futures):
                    cell = futures[future]
                    try:
                        result = future.result()
                    except Exception as exc:
                        result = {
                            "point_id": cell.point_id,
                            "status": "failed",
                            "error_message": str(exc)[:2000],
                        }
                    _fence_job(session, job_id=eval_run.job_id, worker_id=worker_id)
                    metric = _upsert_cell(
                        session,
                        eval_run_id=eval_run_id,
                        job_id=eval_run.job_id,
                        horizon=eval_run.horizon,
                        result=result,
                        item=session.scalar(
                            select(WorkerJobItem).where(
                                WorkerJobItem.job_id == eval_run.job_id,
                                WorkerJobItem.item_key == str(cell.point_id),
                            )
                        )
                        if eval_run.job_id is not None
                        else None,
                    )
                    existing[cell.point_id] = metric
                    _refresh_progress(session, eval_run_id)
                    session.commit()
        else:
            effective_workers = 1

        _fence_job(session, job_id=eval_run.job_id, worker_id=worker_id)
        rows = session.scalars(
            select(ForecastCellMetric)
            .where(
                ForecastCellMetric.eval_run_id == eval_run_id,
                ForecastCellMetric.point_id.in_(point_ids),
            )
            .order_by(ForecastCellMetric.point_id)
        ).all()
        summary = _aggregate(rows, eval_run.horizon, len(point_ids))
        summary["elapsed_seconds"] = round(time.perf_counter() - started, 3)
        summary["worker_processes"] = effective_workers
        summary["pending_points"] = (
            summary["requested_points"]
            - summary["completed_points"]
            - summary["failed_points"]
        )
        summary["protocol"] = (
            "reuses validating backtest_and_predict per frozen active analysis cell; "
            "process workers use no DB connections; point ids, data cutoff and source "
            "fingerprint are frozen; results are idempotent by eval_run_id and point_id"
        )
        eval_run = session.get(ForecastEvalRun, eval_run_id)
        assert eval_run is not None
        eval_run.completed_points = summary["completed_points"]
        eval_run.failed_points = summary["failed_points"]
        eval_run.summary = summary
        eval_run.parameters = {
            **snapshot,
            "horizon": eval_run.horizon,
            "origin_step_days": ORIGIN_STEP_DAYS,
            "worker_processes": effective_workers,
        }
        if summary["completed_points"] == 0:
            message = (
                "没有可回测的活动分析网格"
                if summary["requested_points"] == 0
                else "全部格点回测失败，未生成汇总结果"
            )
            eval_run.status = "failed"
            eval_run.error_message = message
            eval_run.finished_at = datetime.now(UTC)
            session.commit()
            raise RuntimeError(message)
        eval_run.status = "completed"
        eval_run.finished_at = datetime.now(UTC)
        session.commit()
        return summary
    except LeaseLostError:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        eval_run = session.get(ForecastEvalRun, eval_run_id)
        if eval_run is not None:
            rows = session.scalars(
                select(ForecastCellMetric)
                .where(ForecastCellMetric.eval_run_id == eval_run_id)
                .order_by(ForecastCellMetric.point_id)
            ).all()
            summary = _aggregate(
                rows,
                eval_run.horizon,
                int(eval_run.requested_points),
            )
            summary["partial"] = True
            eval_run.completed_points = summary["completed_points"]
            eval_run.failed_points = summary["failed_points"]
            eval_run.summary = summary
            eval_run.status = "failed"
            eval_run.error_message = str(exc)[:2000]
            eval_run.finished_at = datetime.now(UTC)
            session.commit()
        raise
