"""Database-backed job leasing with explicit business-run status synchronization."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from threading import Event, Thread
from typing import Any
from uuid import uuid4

from sqlalchemy import and_, or_, select, text, update
from sqlalchemy.orm import Session

from app.models import ForecastEvalRun, ForecastRun, ImportRun, WorkerJob

ACTIVE_JOB_STATUSES = ("queued", "running", "retrying")
TERMINAL_JOB_STATUSES = ("completed", "failed")
INGESTION_JOB_TYPES = ("import", "incremental_sync")
JOB_CREATION_LOCK_ID = 83627110
RUN_STATUS_BY_JOB_STATUS = {
    "queued": "pending",
    "retrying": "pending",
    "running": "running",
    "completed": "completed",
    "failed": "failed",
}


@dataclass(frozen=True)
class ClaimedJob:
    id: int
    job_type: str
    payload: dict[str, Any]
    attempt_count: int


class JobConflictError(RuntimeError):
    """A distinct ingestion job is already active."""


class LeaseLostError(RuntimeError):
    """The executing worker no longer owns the persistent job lease."""


def _now() -> datetime:
    return datetime.now(UTC)


def _stable_payload(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def idempotency_key(job_type: str, payload: dict[str, Any]) -> str:
    digest = hashlib.sha256(_stable_payload(payload).encode("utf-8")).hexdigest()
    return f"{job_type}:{digest}"


def create_job(
    session: Session,
    *,
    job_type: str,
    payload: dict[str, Any],
    max_attempts: int = 3,
) -> tuple[WorkerJob, bool]:
    """Reuse an identical active job; start a fresh job after a terminal one."""
    if max_attempts < 1:
        raise ValueError("max_attempts 必须至少为 1")
    # Serialize the check-and-insert short transaction across API workers.
    # The unique indexes remain the database-level backstop.
    session.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": JOB_CREATION_LOCK_ID})
    base_key = idempotency_key(job_type, payload)
    active = session.scalar(
        select(WorkerJob)
        .where(
            or_(
                WorkerJob.idempotency_key == base_key,
                WorkerJob.idempotency_key.like(f"{base_key}:%"),
            ),
            WorkerJob.status.in_(ACTIVE_JOB_STATUSES),
        )
        .order_by(WorkerJob.id.desc())
    )
    if active is not None:
        return active, False
    if job_type in INGESTION_JOB_TYPES:
        active_ingestion = session.scalar(
            select(WorkerJob)
            .where(
                WorkerJob.job_type.in_(INGESTION_JOB_TYPES),
                WorkerJob.status.in_(ACTIVE_JOB_STATUSES),
            )
            .order_by(WorkerJob.id.desc())
        )
        if active_ingestion is not None:
            raise JobConflictError("已有导入或增量任务待处理，请等待完成")
    existing = session.scalar(select(WorkerJob).where(WorkerJob.idempotency_key == base_key))
    key = base_key if existing is None else f"{base_key}:{uuid4().hex}"
    job = WorkerJob(
        job_type=job_type,
        status="queued",
        idempotency_key=key,
        payload=payload,
        max_attempts=max_attempts,
    )
    session.add(job)
    session.flush()
    return job, True


def create_import_job(
    session: Session,
    *,
    start_date: date,
    end_date: date,
    bounds: dict[str, float],
    stride: int,
    max_attempts: int = 3,
) -> tuple[WorkerJob, ImportRun, bool]:
    payload = {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "bounds": bounds,
        "stride": stride,
    }
    job, created = create_job(
        session,
        job_type="import",
        payload=payload,
        max_attempts=max_attempts,
    )
    if not created:
        run = session.scalar(select(ImportRun).where(ImportRun.job_id == job.id))
        if run is None:
            raise RuntimeError("活动导入任务缺少业务运行记录")
        return job, run, False
    run = ImportRun(
        job_id=job.id,
        start_date=start_date,
        end_date=end_date,
        bounds=bounds,
        stride=stride,
        status="pending",
    )
    session.add(run)
    session.flush()
    return job, run, True


def create_forecast_job(
    session: Session,
    *,
    point_id: int,
    horizon: int,
    max_attempts: int = 3,
) -> tuple[WorkerJob, ForecastRun, bool]:
    payload = {"point_id": point_id, "horizon": horizon}
    job, created = create_job(
        session,
        job_type="forecast",
        payload=payload,
        max_attempts=max_attempts,
    )
    if not created:
        run = session.scalar(select(ForecastRun).where(ForecastRun.job_id == job.id))
        if run is None:
            raise RuntimeError("活动预测任务缺少业务运行记录")
        return job, run, False
    run = ForecastRun(job_id=job.id, point_id=point_id, horizon=horizon, status="pending")
    session.add(run)
    session.flush()
    return job, run, True


def create_forecast_eval_job(
    session: Session,
    *,
    horizon: int = 3,
    max_attempts: int = 3,
) -> tuple[WorkerJob, ForecastEvalRun, bool]:
    if horizon not in (1, 2, 3):
        raise ValueError("全海域回测步长仅支持 1–3 天")
    payload = {"horizon": horizon}
    job, created = create_job(
        session,
        job_type="forecast_eval",
        payload=payload,
        max_attempts=max_attempts,
    )
    if not created:
        run = session.scalar(
            select(ForecastEvalRun).where(ForecastEvalRun.job_id == job.id)
        )
        if run is None:
            raise RuntimeError("活动全海域回测任务缺少业务运行记录")
        return job, run, False
    run = ForecastEvalRun(job_id=job.id, horizon=horizon, status="pending")
    session.add(run)
    session.flush()
    return job, run, True


def create_incremental_job(
    session: Session,
    *,
    target_dates: list[date],
    bounds: dict[str, float],
    stride: int,
    data_maturity: str = "final",
    advance_watermark: bool = True,
    max_attempts: int = 3,
) -> tuple[WorkerJob, ImportRun, bool]:
    dates = sorted(set(target_dates))
    if not dates:
        raise ValueError("增量任务至少需要一个日期")
    if data_maturity not in ("preliminary", "final"):
        raise ValueError("data_maturity 必须是 preliminary 或 final")
    payload = {
        "dates": [day.isoformat() for day in dates],
        "bounds": bounds,
        "stride": stride,
        "data_maturity": data_maturity,
        "advance_watermark": advance_watermark,
    }
    job, created = create_job(
        session,
        job_type="incremental_sync",
        payload=payload,
        max_attempts=max_attempts,
    )
    if not created:
        run = session.scalar(select(ImportRun).where(ImportRun.job_id == job.id))
        if run is None:
            raise RuntimeError("活动增量任务缺少业务运行记录")
        return job, run, False
    run = ImportRun(
        job_id=job.id,
        start_date=dates[0],
        end_date=dates[-1],
        bounds=bounds,
        stride=stride,
        data_maturity=data_maturity,
        status="pending",
    )
    session.add(run)
    session.flush()
    return job, run, True


def _sync_run_status(session: Session, job_id: int, job_status: str, error_message: str | None = None) -> None:
    run_status = RUN_STATUS_BY_JOB_STATUS[job_status]
    now = _now()
    import_filters = [ImportRun.job_id == job_id]
    # Full-grid evaluation runs share the evaluation job id for provenance but
    # their terminal state is owned by the cell metrics, not this job mapper.
    forecast_filters = [
        ForecastRun.job_id == job_id,
        ForecastRun.eval_run_id.is_(None),
    ]
    eval_filters = [ForecastEvalRun.job_id == job_id]
    if run_status in ("pending", "running"):
        # A worker may die after the business transaction commits but before
        # the job terminal write. Never regress that completed run while the
        # replacement worker marks the job for a no-op completion.
        import_filters.append(ImportRun.status != "completed")
        forecast_filters.append(ForecastRun.status != "completed")
        eval_filters.append(ForecastEvalRun.status != "completed")
    if run_status == "failed":
        # A worker can die after the business transaction commits but before
        # the job terminal write. A failed/expired job must never rewrite that
        # already completed scientific result as failed.
        import_filters.append(ImportRun.status != "completed")
        forecast_filters.append(ForecastRun.status != "completed")
        eval_filters.append(ForecastEvalRun.status != "completed")
    import_values: dict[str, Any] = {"status": run_status}
    forecast_values: dict[str, Any] = {"status": run_status}
    eval_values: dict[str, Any] = {"status": run_status}
    if run_status in ("pending", "running"):
        import_values.update(finished_at=None)
        forecast_values.update(finished_at=None)
        eval_values.update(finished_at=None)
    if run_status == "completed":
        import_values.update(finished_at=now, error_message=None)
        forecast_values.update(finished_at=now, error_message=None)
        eval_values.update(finished_at=now, error_message=None)
    if run_status == "failed":
        import_values.update(finished_at=now, error_message=error_message)
        forecast_values.update(finished_at=now, error_message=error_message)
        eval_values.update(finished_at=now, error_message=error_message)
    session.execute(
        update(ImportRun).where(*import_filters).values(**import_values)
    )
    session.execute(
        update(ForecastRun).where(*forecast_filters).values(**forecast_values)
    )
    session.execute(
        update(ForecastEvalRun).where(*eval_filters).values(**eval_values)
    )


def _mark_failed(
    session: Session,
    job: WorkerJob,
    *,
    worker_id: str,
    message: str,
) -> None:
    if _has_completed_business_run(session, job.id):
        job.status = "completed"
        job.error_message = None
        job.lease_owner = None
        job.lease_expires_at = None
        job.finished_at = _now()
        _sync_run_status(session, job.id, "completed")
        session.commit()
        return
    job.status = "failed"
    job.error_message = message[:2000]
    job.lease_owner = None
    job.lease_expires_at = None
    job.finished_at = _now()
    _sync_run_status(session, job.id, "failed", job.error_message)
    session.commit()


def _has_completed_business_run(session: Session, job_id: int) -> bool:
    return any(
        session.scalar(select(model.id).where(model.job_id == job_id, model.status == "completed").limit(1))
        is not None
        for model in (ImportRun, ForecastRun, ForecastEvalRun)
    )


def claim_job(
    session: Session,
    *,
    worker_id: str,
    lease_seconds: int = 60,
) -> ClaimedJob | None:
    """Claim one queued or expired running job without blocking other workers."""
    now = _now()
    active = or_(
        WorkerJob.status.in_(("queued", "retrying")),
        and_(
            WorkerJob.status == "running",
            or_(WorkerJob.lease_expires_at.is_(None), WorkerJob.lease_expires_at < now),
        ),
    )
    for _ in range(20):
        job = session.scalar(
            select(WorkerJob)
            .where(active)
            .order_by(WorkerJob.created_at, WorkerJob.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            session.rollback()
            return None
        if job.status == "running" and job.attempt_count >= job.max_attempts:
            _mark_failed(session, job, worker_id=worker_id, message="租约过期且已达到最大尝试次数")
            continue
        if job.status == "running":
            job.status = "retrying"
            job.lease_owner = None
            job.lease_expires_at = None
            _sync_run_status(session, job.id, "retrying")
        job.attempt_count += 1
        job.status = "running"
        job.lease_owner = worker_id
        job.lease_expires_at = now + timedelta(seconds=lease_seconds)
        job.heartbeat_at = now
        _sync_run_status(session, job.id, "running")
        session.commit()
        return ClaimedJob(
            id=job.id,
            job_type=job.job_type,
            payload=dict(job.payload),
            attempt_count=job.attempt_count,
        )
    session.rollback()
    return None


def heartbeat(
    session: Session,
    *,
    job_id: int,
    worker_id: str,
    lease_seconds: int = 60,
) -> bool:
    now = _now()
    result = session.execute(
        update(WorkerJob)
        .where(
            WorkerJob.id == job_id,
            WorkerJob.status == "running",
            WorkerJob.lease_owner == worker_id,
        )
        .values(heartbeat_at=now, lease_expires_at=now + timedelta(seconds=lease_seconds))
    )
    session.commit()
    return result.rowcount == 1


def finish_job(
    session: Session,
    *,
    job_id: int,
    worker_id: str,
) -> bool:
    job = session.get(WorkerJob, job_id, with_for_update=True)
    now = _now()
    if (
        job is None
        or job.status != "running"
        or job.lease_owner != worker_id
        or job.lease_expires_at is None
        or job.lease_expires_at <= now
    ):
        session.rollback()
        return False
    job.status = "completed"
    job.error_message = None
    job.lease_owner = None
    job.lease_expires_at = None
    job.finished_at = _now()
    _sync_run_status(session, job.id, "completed")
    session.commit()
    return True


def fail_job(
    session: Session,
    *,
    job_id: int,
    worker_id: str,
    message: str,
    retryable: bool,
) -> bool:
    job = session.get(WorkerJob, job_id, with_for_update=True)
    now = _now()
    if (
        job is None
        or job.status != "running"
        or job.lease_owner != worker_id
        or job.lease_expires_at is None
        or job.lease_expires_at <= now
    ):
        session.rollback()
        return False
    job.error_message = message[:2000]
    job.lease_owner = None
    job.lease_expires_at = None
    if retryable and job.attempt_count < job.max_attempts:
        job.status = "retrying"
        job.finished_at = None
        _sync_run_status(session, job.id, "retrying", job.error_message)
    else:
        if _has_completed_business_run(session, job.id):
            job.status = "completed"
            job.error_message = None
        else:
            job.status = "failed"
        job.finished_at = _now()
        _sync_run_status(session, job.id, job.status, job.error_message)
    session.commit()
    return True


def make_lease_check(
    session_factory: Callable[[], Session],
    *,
    job_id: int,
    worker_id: str,
) -> Callable[[], None]:
    """Return a fail-closed check used immediately before business commits."""

    def check() -> None:
        with session_factory() as session:
            owned = session.scalar(
                select(WorkerJob.id).where(
                    WorkerJob.id == job_id,
                    WorkerJob.status == "running",
                    WorkerJob.lease_owner == worker_id,
                    WorkerJob.lease_expires_at.is_not(None),
                    WorkerJob.lease_expires_at > _now(),
                )
            )
        if owned is None:
            raise LeaseLostError("worker租约已失效，旧执行者停止写入")

    return check


class LeaseHeartbeat:
    """Renew a worker lease from a daemon thread using its own DB session."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        *,
        job_id: int,
        worker_id: str,
        interval_seconds: int = 15,
        lease_seconds: int = 60,
        on_heartbeat: Callable[[], None] | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.job_id = job_id
        self.worker_id = worker_id
        self.interval_seconds = interval_seconds
        self.lease_seconds = lease_seconds
        self.on_heartbeat = on_heartbeat
        self.stop = Event()
        self.lost = Event()
        self.thread = Thread(target=self._run, name=f"job-heartbeat-{job_id}", daemon=True)

    def _run(self) -> None:
        while not self.stop.wait(self.interval_seconds):
            with self.session_factory() as session:
                try:
                    if not heartbeat(
                        session,
                        job_id=self.job_id,
                        worker_id=self.worker_id,
                        lease_seconds=self.lease_seconds,
                    ):
                        self.lost.set()
                        return
                    if self.on_heartbeat is not None:
                        self.on_heartbeat()
                except Exception:
                    session.rollback()

    def __enter__(self) -> LeaseHeartbeat:
        self.thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop.set()
        self.thread.join(timeout=2)
