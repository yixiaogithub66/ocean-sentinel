import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from app.api.common import audit, commit, flush, paginate, row_dict
from app.db import SessionLocal
from app.dependencies import CurrentUser, Db, require_roles
from app.models import AuditLog, DataSource, ForecastRun, ImportRun, User
from app.schemas import ImportRequest

router = APIRouter(prefix="/data", tags=["数据来源与导入"])
Admin = Annotated[User, Depends(require_roles("admin"))]
logger = logging.getLogger(__name__)


def recover_interrupted_jobs(db: Session) -> dict[str, int]:
    ids = list(db.scalars(update(ImportRun).where(ImportRun.status.in_(["pending", "running"])).values(
        status="failed", finished_at=datetime.now(UTC),
        error_message="上次本地API进程已退出，导入被中断。请重新提交相同范围，唯一约束将保证幂等导入。",
    ).returning(ImportRun.id)))
    if ids:
        db.add(AuditLog(action="data.import.recovered", entity_type="import_run", details={"interrupted_run_ids": ids}))
    forecast_ids = list(db.scalars(update(ForecastRun).where(ForecastRun.status.in_(["pending", "running"])).values(
        status="failed", finished_at=datetime.now(UTC),
        error_message="上次本地API进程已退出，预测被中断。请重新运行，未完成运行不作为有效预测。",
    ).returning(ForecastRun.id)))
    if forecast_ids:
        db.add(AuditLog(action="forecast.recovered", entity_type="forecast_run", details={"interrupted_run_ids": forecast_ids}))
    db.commit()
    return {"imports": len(ids), "forecasts": len(forecast_ids)}


@router.get("/sources")
def sources(db: Db, user: CurrentUser) -> list[dict]:
    return [row_dict(source) for source in db.scalars(select(DataSource).order_by(DataSource.id))]


@router.get("/imports")
def imports(db: Db, user: CurrentUser, page: int = Query(default=1, ge=1), page_size: int = Query(default=50, ge=1, le=200)) -> dict:
    return paginate(db, select(*ImportRun.__table__.columns).order_by(ImportRun.started_at.desc(), ImportRun.id.desc()), page, page_size)


def execute_import(run_id: int, body: ImportRequest) -> None:
    from app.services.ocean_data import import_noaa
    with SessionLocal() as db:
        try:
            import_noaa(db, start_date=body.start_date, end_date=body.end_date, bounds=body.bounds.model_dump(), stride=body.stride, run_id=run_id)
        except Exception:
            db.rollback()
            run = db.get(ImportRun, run_id)
            if run and run.status in ("pending", "running"):
                run.status = "failed"
                run.error_message = "导入任务异常终止，请检查本地服务日志"
                run.finished_at = datetime.now(UTC)
                db.commit()
            logger.exception("NOAA import run %s failed", run_id)


@router.post("/import", status_code=202)
def start_import(body: ImportRequest, background_tasks: BackgroundTasks, db: Db, user: Admin) -> dict:
    from app.services.ocean_data import normalize_request
    try:
        normalize_request(body.start_date, body.end_date, body.bounds.model_dump(), body.stride)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    db.execute(text("SELECT pg_advisory_xact_lock(83627112)"))
    active = db.scalar(select(func.count()).select_from(ImportRun).where(ImportRun.status.in_(["pending", "running"]))) or 0
    if active:
        raise HTTPException(409, "已有导入任务待处理或运行中，请等待完成")
    run = ImportRun(start_date=body.start_date, end_date=body.end_date, bounds=body.bounds.model_dump(), stride=body.stride, status="pending")
    db.add(run)
    flush(db)
    audit(db, user.id, "data.import", "import_run", run.id, {"start_date": str(body.start_date), "end_date": str(body.end_date), "stride": body.stride})
    commit(db)
    background_tasks.add_task(execute_import, run.id, body)
    return {"id": run.id, "status": run.status}
