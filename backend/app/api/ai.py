from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.dependencies import CurrentUser, Db, require_roles
from app.models import Observation, QueryLog, User
from app.services.ai_query import (
    ProviderUnavailable,
    execute_readonly,
    explain_result,
    plan_query,
    readable_database_error,
    safe_schema,
)
from app.services.sql_guard import ALLOWED_VIEWS, UnsafeSQL

router = APIRouter(prefix="/ai", tags=["AI SQL"])
Analyst = Annotated[User, Depends(require_roles("admin", "analyst"))]


class QueryRequest(BaseModel):
    question: str = Field(default="", max_length=2000)
    sql: str | None = Field(default=None, max_length=16000)


@router.get("/status")
def ai_status(user: CurrentUser):
    settings = get_settings()
    return {"configured": bool(settings.deepseek_api_key), "provider": "DeepSeek", "model": settings.deepseek_model,
            "allowed_views": sorted(ALLOWED_VIEWS), "max_rows": settings.sql_max_rows}


@router.get("/schema")
def schema(user: CurrentUser):
    return {"views": safe_schema(), "example_questions": ["最新一天各海域的平均海温是多少？", "最近30天南海平均海温如何变化？", "最新一天距平最高的10个网格点在哪里？"],
            "examples": [{"question": "最新网格海温排名", "sql": "SELECT point_name, area_name, observed_on, sst, anomaly FROM v_latest_observations ORDER BY sst DESC LIMIT 10"},
                         {"question": "各海域最新日均海温", "sql": "SELECT * FROM v_area_daily WHERE observed_on = (SELECT MAX(observed_on) FROM v_area_daily) ORDER BY mean_sst DESC"}]}


@router.post("/query")
def query(payload: QueryRequest, db: Db, user: Analyst):
    if not payload.question.strip() and not payload.sql:
        raise HTTPException(422, "请输入自然语言问题或 SQL")
    manual = bool(payload.sql)
    settings = get_settings()
    provider = "manual" if manual else "DeepSeek"
    sql = payload.sql
    question = payload.question.strip() or "手动只读 SQL 查询"
    log = QueryLog(user_id=user.id, question=question, sql=sql, provider=provider,
                   model=None if manual else settings.deepseek_model, status="error", row_count=0, elapsed_ms=0)
    try:
        if not manual:
            latest = db.scalar(select(func.max(Observation.observed_on)))
            sql = plan_query(question, safe_schema(), latest.isoformat() if latest else None)
        log.sql = sql
        result = execute_readonly(sql)
        log.status = "success"
        log.row_count = result["row_count"]
        log.elapsed_ms = result["elapsed_ms"]
        db.add(log)
        db.commit()
        explanation = (f"已通过只读校验并执行，返回 {result['row_count']} 行。" if manual else explain_result(question, result))
        return {"id": log.id, "question": question, **result, "explanation": explanation,
                "provider": provider, "model": None if manual else settings.deepseek_model}
    except (UnsafeSQL, ProviderUnavailable, SQLAlchemyError) as exc:
        db.rollback()
        message = readable_database_error(exc) if isinstance(exc, SQLAlchemyError) else str(exc)
        log.status = "blocked" if isinstance(exc, UnsafeSQL) else "error"
        log.error_message = message
        db.add(log)
        db.commit()
        raise HTTPException(400 if isinstance(exc, UnsafeSQL) else 503 if isinstance(exc, ProviderUnavailable) else 422, message) from None


@router.get("/history")
def history(db: Db, user: CurrentUser, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    condition = [] if user.role == "admin" else [QueryLog.user_id == user.id]
    total = db.scalar(select(func.count()).select_from(QueryLog).where(*condition))
    logs = db.scalars(select(QueryLog).where(*condition).order_by(QueryLog.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [{"id": item.id, "question": item.question, "sql": item.sql, "provider": item.provider,
                       "model": item.model, "status": item.status, "row_count": item.row_count,
                       "elapsed_ms": item.elapsed_ms, "error_message": item.error_message,
                       "created_at": item.created_at} for item in logs],
            "total": total, "page": page, "page_size": page_size}
