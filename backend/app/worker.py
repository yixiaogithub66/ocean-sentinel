"""Independent database-backed task worker for long-running Ocean Sentinel jobs."""

from __future__ import annotations

import logging
import os
import signal
import socket
import tempfile
from datetime import date
from pathlib import Path
from threading import Event
from typing import Any

from sqlalchemy import select

from app.db import SessionLocal
from app.models import ForecastEvalRun, ForecastRun, ImportRun
from app.services.job_manager import (
    ClaimedJob,
    LeaseHeartbeat,
    LeaseLostError,
    claim_job,
    fail_job,
    finish_job,
    make_lease_check,
)

logger = logging.getLogger("ocean-sentinel.worker")
WORKER_ID = f"{socket.gethostname()}:{os.getpid()}"
POLL_SECONDS = max(1, int(os.getenv("WORKER_POLL_SECONDS", "2")))
LEASE_SECONDS = max(10, int(os.getenv("WORKER_LEASE_SECONDS", "60")))
HEARTBEAT_SECONDS = max(5, int(os.getenv("WORKER_HEARTBEAT_SECONDS", "15")))
HEALTH_FILE = Path(tempfile.gettempdir()) / "ocean-worker-health"


def _mark_healthy() -> None:
    try:
        HEALTH_FILE.touch()
    except OSError:
        logger.warning("could not update worker health file %s", HEALTH_FILE)


def _execute_import(job: ClaimedJob, lease_check) -> None:
    from app.services.ocean_data import import_noaa

    with SessionLocal() as session:
        run = session.scalar(select(ImportRun).where(ImportRun.job_id == job.id))
        if run is None:
            raise RuntimeError("导入任务缺少业务运行记录")
        if run.status == "completed":
            return
        payload = job.payload
        import_noaa(
            session,
            start_date=date.fromisoformat(payload["start_date"]),
            end_date=date.fromisoformat(payload["end_date"]),
            bounds=payload["bounds"],
            stride=int(payload["stride"]),
            run_id=run.id,
            lease_check=lease_check,
        )


def _execute_forecast(job: ClaimedJob, lease_check) -> None:
    from app.services.forecasting import run_forecast

    with SessionLocal() as session:
        run = session.scalar(select(ForecastRun).where(ForecastRun.job_id == job.id))
        if run is None:
            raise RuntimeError("预测任务缺少业务运行记录")
        if run.status == "completed":
            return
        run_forecast(
            session,
            point_id=run.point_id,
            horizon=run.horizon,
            run_id=run.id,
            lease_check=lease_check,
        )


def _execute_incremental(job: ClaimedJob, lease_check) -> None:
    from app.services.incremental import sync_incremental

    with SessionLocal() as session:
        run = session.scalar(select(ImportRun).where(ImportRun.job_id == job.id))
        if run is None:
            raise RuntimeError("增量任务缺少业务运行记录")
        if run.status == "completed":
            return
        payload = job.payload
        target_dates = [date.fromisoformat(day) for day in payload["dates"]]
        sync_incremental(
            session,
            run_id=run.id,
            target_dates=target_dates,
            bounds=payload["bounds"],
            stride=int(payload["stride"]),
            advance_watermark=bool(payload.get("advance_watermark", True)),
            lease_check=lease_check,
        )


def _execute_forecast_eval(job: ClaimedJob, lease_check) -> None:
    from app.services.forecast_evaluation import run_forecast_evaluation

    with SessionLocal() as session:
        run = session.scalar(
            select(ForecastEvalRun).where(ForecastEvalRun.job_id == job.id)
        )
        if run is None:
            raise RuntimeError("全海域回测任务缺少业务运行记录")
        if run.status == "completed":
            return
        run_forecast_evaluation(
            session,
            eval_run_id=run.id,
            worker_id=WORKER_ID,
        )


def _execute(job: ClaimedJob, lease_check) -> None:
    handlers = {
        "import": _execute_import,
        "incremental_sync": _execute_incremental,
        "forecast": _execute_forecast,
        "forecast_eval": _execute_forecast_eval,
    }
    handler = handlers.get(job.job_type)
    if handler is None:
        raise RuntimeError(f"未实现的任务类型：{job.job_type}")
    handler(job, lease_check)


def run_once() -> bool:
    with SessionLocal() as session:
        job = claim_job(
            session,
            worker_id=WORKER_ID,
            lease_seconds=LEASE_SECONDS,
        )
    if job is None:
        return False
    logger.info("claimed job %s (%s), attempt %s", job.id, job.job_type, job.attempt_count)
    lease_check = make_lease_check(
        SessionLocal,
        job_id=job.id,
        worker_id=WORKER_ID,
    )
    with LeaseHeartbeat(
        SessionLocal,
        job_id=job.id,
        worker_id=WORKER_ID,
        interval_seconds=HEARTBEAT_SECONDS,
        lease_seconds=LEASE_SECONDS,
        on_heartbeat=_mark_healthy,
    ) as heartbeat:
        try:
            _execute(job, lease_check)
            if heartbeat.lost.is_set():
                raise LeaseLostError("worker租约已失效，旧执行者停止写入")
        except Exception as exc:
            logger.exception("job %s failed", job.id)
            with SessionLocal() as session:
                fail_job(
                    session,
                    job_id=job.id,
                    worker_id=WORKER_ID,
                    message=str(exc),
                    retryable=True,
                )
        else:
            with SessionLocal() as session:
                if not finish_job(session, job_id=job.id, worker_id=WORKER_ID):
                    logger.warning("job %s completed without a valid lease", job.id)
    return True


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    stopped = Event()

    def request_stop(*_: Any) -> None:
        stopped.set()

    signal.signal(signal.SIGINT, request_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, request_stop)
    logger.info(
        "worker %s started (poll=%ss lease=%ss heartbeat=%ss)",
        WORKER_ID,
        POLL_SECONDS,
        LEASE_SECONDS,
        HEARTBEAT_SECONDS,
    )
    _mark_healthy()
    while not stopped.is_set():
        try:
            if not run_once():
                stopped.wait(POLL_SECONDS)
            _mark_healthy()
        except Exception:
            logger.exception("worker loop failed")
            stopped.wait(POLL_SECONDS)
    logger.info("worker %s stopped", WORKER_ID)


if __name__ == "__main__":
    main()
