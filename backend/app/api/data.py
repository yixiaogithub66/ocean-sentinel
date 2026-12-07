from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.common import audit, commit, paginate, row_dict
from app.dependencies import CurrentUser, Db, require_roles
from app.models import DataSource, ImportRun, IngestionWatermark, User, WorkerJob
from app.schemas import (
    ImportRequest,
    IncrementalRefetchRequest,
    IncrementalSyncRequest,
)

router = APIRouter(prefix="/data", tags=["数据来源与导入"])
Admin = Annotated[User, Depends(require_roles("admin"))]
MAX_CLIMATOLOGY_BYTES = 20 * 1024 * 1024


def _require_global_incremental_scope(bounds: dict[str, float], stride: int) -> None:
    from app.services.ocean_data import DEFAULT_BOUNDS

    if stride != 8 or any(
        abs(float(bounds[key]) - DEFAULT_BOUNDS[key]) > 1e-9
        for key in DEFAULT_BOUNDS
    ):
        raise ValueError(
            "增量同步固定使用当前活动分析网格的默认范围和 stride=8；不能提交子范围"
        )


@router.get("/sources")
def sources(db: Db, user: CurrentUser) -> list[dict]:
    return [row_dict(source) for source in db.scalars(select(DataSource).order_by(DataSource.id))]


@router.post("/climatology/import", status_code=201)
async def climatology_import(
    db: Db,
    user: Admin,
    file: UploadFile = File(...),
    name: str = Form(..., min_length=1, max_length=200),
    source_url: str = Form(..., min_length=1, max_length=1000),
    expected_sha256: str | None = Form(default=None, min_length=64, max_length=64),
) -> dict:
    from app.services.marine_heatwave_service import (
        baseline_payload,
        import_climatology,
    )

    payload = await file.read(MAX_CLIMATOLOGY_BYTES + 1)
    if len(payload) > MAX_CLIMATOLOGY_BYTES:
        raise HTTPException(413, "气候态文件不得超过20MB")
    try:
        baseline = import_climatology(
            db,
            payload,
            name=name,
            source_url=source_url,
            imported_by=user.id,
            expected_sha256=expected_sha256,
        )
        audit(
            db,
            user.id,
            "climatology.import",
            "climatology_baseline",
            baseline.id,
            {
                "sha256": baseline.sha256,
                "row_count": baseline.row_count,
                "is_standard_30y": baseline.is_standard_30y,
            },
        )
        commit(db)
    except ValueError as exc:
        db.rollback()
        status_code = 409 if "已导入" in str(exc) else 422
        raise HTTPException(status_code, str(exc)) from None
    return baseline_payload(baseline) or {}


@router.get("/imports")
def imports(db: Db, user: CurrentUser, page: int = Query(default=1, ge=1), page_size: int = Query(default=50, ge=1, le=200)) -> dict:
    query = (
        select(
            *ImportRun.__table__.columns,
            WorkerJob.status.label("job_status"),
            WorkerJob.job_type.label("job_type"),
            WorkerJob.attempt_count.label("job_attempt_count"),
            WorkerJob.max_attempts.label("job_max_attempts"),
            WorkerJob.heartbeat_at.label("job_heartbeat_at"),
            WorkerJob.lease_expires_at.label("job_lease_expires_at"),
        )
        .outerjoin(WorkerJob, ImportRun.job_id == WorkerJob.id)
        .order_by(ImportRun.started_at.desc(), ImportRun.id.desc())
    )
    return paginate(db, query, page, page_size)


@router.get("/watermarks")
def watermarks(db: Db, user: CurrentUser) -> list[dict]:
    return [
        row_dict(row)
        for row in db.scalars(select(IngestionWatermark).order_by(IngestionWatermark.id))
    ]


@router.get("/incremental/status")
def incremental_status(
    db: Db,
    user: CurrentUser,
    through_date: date | None = Query(default=None),
) -> dict:
    from app.services.incremental import status

    try:
        return status(db, through_date=through_date)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/incremental/sync", status_code=202)
def start_incremental_sync(
    body: IncrementalSyncRequest,
    response: Response,
    db: Db,
    user: Admin,
) -> dict:
    from app.services.incremental import missing_dates_for_sync
    from app.services.job_manager import JobConflictError, create_incremental_job
    from app.services.ocean_data import normalize_request

    try:
        source_row, _, target, _, missing = missing_dates_for_sync(
            db, through_date=body.through_date
        )
        _require_global_incremental_scope(
            body.bounds.model_dump(),
            body.stride,
        )
        if not missing:
            response.status_code = 200
            return {
                "status": "up_to_date",
                "through_date": target,
                "missing_dates": [],
                "job_id": None,
            }
        normalize_request(
            missing[0],
            missing[-1],
            body.bounds.model_dump(),
            body.stride,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    try:
        job, run, created = create_incremental_job(
            db,
            target_dates=missing,
            bounds=body.bounds.model_dump(),
            stride=body.stride,
        )
    except (IntegrityError, JobConflictError):
        db.rollback()
        raise HTTPException(409, "已有导入或增量任务待处理，请等待完成") from None
    if created:
        audit(
            db,
            user.id,
            "data.incremental_sync",
            "import_run",
            run.id,
            {
                "source_id": source_row.id,
                "dates": [day.isoformat() for day in missing],
                "job_id": job.id,
            },
        )
    commit(db)
    return {
        "status": "pending",
        "run_id": run.id,
        "job_id": job.id,
        "through_date": target,
        "missing_dates": [day.isoformat() for day in missing],
    }


@router.post("/incremental/refetch", status_code=202)
def start_incremental_refetch(
    body: IncrementalRefetchRequest,
    db: Db,
    user: Admin,
) -> dict:
    from app.services.incremental import active_point_count, source
    from app.services.job_manager import JobConflictError, create_incremental_job
    from app.services.ocean_data import normalize_request

    try:
        source_row = source(db)
        if active_point_count(db) <= 0:
            raise ValueError("活动分析网格为空，请先完成基准导入")
        _require_global_incremental_scope(
            body.bounds.model_dump(),
            body.stride,
        )
        normalize_request(
            body.target_date,
            body.target_date,
            body.bounds.model_dump(),
            body.stride,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    try:
        job, run, created = create_incremental_job(
            db,
            target_dates=[body.target_date],
            bounds=body.bounds.model_dump(),
            stride=body.stride,
            advance_watermark=False,
        )
    except (IntegrityError, JobConflictError):
        db.rollback()
        raise HTTPException(409, "已有导入或增量任务待处理，请等待完成") from None
    if created:
        audit(
            db,
            user.id,
            "data.incremental_refetch",
            "import_run",
            run.id,
            {
                "source_id": source_row.id,
                "date": body.target_date.isoformat(),
                "job_id": job.id,
            },
        )
    commit(db)
    return {
        "status": "pending",
        "run_id": run.id,
        "job_id": job.id,
        "target_date": body.target_date,
    }


@router.get("/jobs/{job_id}")
def job_status(job_id: int, db: Db, user: CurrentUser) -> dict:
    job = db.get(WorkerJob, job_id)
    if job is None:
        raise HTTPException(404, "任务不存在")
    return {
        "id": job.id,
        "job_type": job.job_type,
        "status": job.status,
        "attempt_count": job.attempt_count,
        "max_attempts": job.max_attempts,
        "heartbeat_at": job.heartbeat_at,
        "lease_expires_at": job.lease_expires_at,
        "error_message": job.error_message,
        "created_at": job.created_at,
        "finished_at": job.finished_at,
    }


@router.post("/import", status_code=202)
def start_import(body: ImportRequest, db: Db, user: Admin) -> dict:
    from app.services.ocean_data import normalize_request
    try:
        normalize_request(body.start_date, body.end_date, body.bounds.model_dump(), body.stride)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    from app.services.job_manager import JobConflictError, create_import_job

    try:
        job, run, created = create_import_job(
            db,
            start_date=body.start_date,
            end_date=body.end_date,
            bounds=body.bounds.model_dump(),
            stride=body.stride,
        )
    except (IntegrityError, JobConflictError):
        db.rollback()
        raise HTTPException(409, "已有不同范围的导入任务待处理或运行中，请等待完成") from None
    if created:
        audit(
            db,
            user.id,
            "data.import",
            "import_run",
            run.id,
            {
                "start_date": str(body.start_date),
                "end_date": str(body.end_date),
                "stride": body.stride,
                "job_id": job.id,
            },
        )
    commit(db)
    return {"id": run.id, "status": run.status, "job_id": job.id}
