import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import admin, ai, auth, data, science
from app.config import get_settings
from app.db import SessionLocal, engine

settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI):
    from app.api.data import recover_interrupted_jobs

    # A dedicated session-level advisory lock makes in-process job ownership explicit.
    # This local application runs one API worker; a second worker must not mark its jobs interrupted.
    with engine.connect() as lock_connection:
        acquired = lock_connection.scalar(text("SELECT pg_try_advisory_lock(83627113)"))
        lock_connection.commit()
        if not acquired:
            raise RuntimeError("Ocean Sentinel仅支持单实例单worker；已有API服务持有运行锁")
        try:
            with SessionLocal() as session:
                recover_interrupted_jobs(session)
            yield
        finally:
            lock_connection.execute(text("SELECT pg_advisory_unlock(83627113)"))
            lock_connection.commit()


app = FastAPI(title="Ocean Sentinel / 海温智测", version=settings.app_version, description="NOAA海表温度格点分析、本地预警、短期预测与安全自然语言SQL", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])
for router in (auth.router, science.router, data.router, admin.router, ai.router):
    app.include_router(router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["健康检查"])
def health():
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"service": "ocean-sentinel", "status": "degraded", "database": "unavailable", "version": settings.app_version, "deepseek_configured": bool(settings.deepseek_api_key)})
    return {"service": "ocean-sentinel", "status": "ok", "database": "connected", "version": settings.app_version, "deepseek_configured": bool(settings.deepseek_api_key)}


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logging.getLogger(__name__).error("Database operation failed: %s", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "数据库暂时不可用，请稍后重试"})
