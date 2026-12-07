import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import admin, ai, auth, data, science
from app.config import get_settings
from app.db import SessionLocal

settings = get_settings()


app = FastAPI(title="Ocean Sentinel / 海温智测", version=settings.app_version, description="NOAA海表温度格点分析、本地预警、短期预测与安全自然语言SQL")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])
for router in (auth.router, science.router, data.router, admin.router, ai.router):
    app.include_router(router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["健康检查"])
def health():
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(status_code=503, content={"service": "ocean-sentinel", "status": "degraded", "database": "unavailable", "version": settings.app_version, "deepseek_configured": bool(settings.deepseek_api_key), "worker_jobs": True})
    return {"service": "ocean-sentinel", "status": "ok", "database": "connected", "version": settings.app_version, "deepseek_configured": bool(settings.deepseek_api_key), "worker_jobs": True}


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logging.getLogger(__name__).error("Database operation failed: %s", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "数据库暂时不可用，请稍后重试"})
