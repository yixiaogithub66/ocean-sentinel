from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text

from app.api.auth import public_user
from app.api.common import audit, commit, flush, paginate
from app.dependencies import Db, require_roles
from app.models import AuditLog, User
from app.schemas import UserCreate, UserUpdate
from app.security import hash_password

router = APIRouter(prefix="/admin", tags=["系统管理"], dependencies=[Depends(require_roles("admin"))])
Admin = Annotated[User, Depends(require_roles("admin"))]


@router.get("/users")
def users(db: Db) -> list[dict]:
    return [public_user(user) for user in db.scalars(select(User).order_by(User.id))]


@router.post("/users", status_code=201)
def create_user(body: UserCreate, db: Db, user: Admin) -> dict:
    created = User(username=body.username, display_name=body.display_name, role=body.role, password_hash=hash_password(body.password))
    db.add(created)
    flush(db)
    audit(db, user.id, "user.create", "user", created.id, {"role": body.role})
    commit(db)
    return public_user(created)


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, db: Db, user: Admin) -> dict:
    # Serialize administrator membership changes so concurrent demotions cannot remove every administrator.
    db.execute(text("SELECT pg_advisory_xact_lock(83627111)"))
    target = db.get(User, user_id, with_for_update=True)
    if not target:
        raise HTTPException(404, "账户不存在")
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    active_admins = db.scalar(select(func.count()).select_from(User).where(User.role == "admin", User.is_active)) or 0
    removes_admin = changes.get("role", target.role) != "admin" or not changes.get("is_active", target.is_active)
    if target.is_active and target.role == "admin" and removes_admin and active_admins <= 1:
        raise HTTPException(409, "必须保留至少一个启用的管理员")
    for key, value in changes.items():
        if key == "password":
            target.password_hash = hash_password(value)
        else:
            setattr(target, key, value)
    safe_changes = {key: value for key, value in changes.items() if key != "password"}
    if "password" in changes:
        safe_changes["password_changed"] = True
    audit(db, user.id, "user.update", "user", user_id, safe_changes)
    commit(db)
    return public_user(target)


@router.get("/audit")
def audit_logs(db: Db, page: int = Query(default=1, ge=1), page_size: int = Query(default=50, ge=1, le=200)) -> dict:
    return paginate(db, select(*AuditLog.__table__.columns).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()), page, page_size)


@router.get("/database")
def database_info(db: Db) -> dict:
    table_names = [
        "users", "sea_areas", "monitoring_points", "data_sources", "import_runs",
        "observations", "alert_rules", "alerts", "forecast_runs", "forecasts",
        "query_logs", "audit_logs", "worker_jobs", "worker_job_items",
        "ingestion_watermarks", "forecast_eval_runs", "forecast_cell_metrics",
        "climatology_baselines", "climatology_daily_stats", "mhw_events",
    ]
    # All identifiers originate in this fixed application list, never in user input.
    counts = {name: db.scalar(text(f'SELECT count(*) FROM public."{name}"')) for name in table_names}
    indexes = [dict(row) for row in db.execute(text("SELECT tablename AS table_name, indexname AS index_name, indexdef AS definition FROM pg_indexes WHERE schemaname = 'public' ORDER BY tablename,indexname")).mappings()]
    return {"engine": "PostgreSQL", "database_size_bytes": db.scalar(text("SELECT pg_database_size(current_database())")), "counts": counts, "indexes": indexes, "storage_note": "经纬度使用WGS84数值列与B-tree复合索引；空间筛选先做包围盒初筛，再以受控ocean_haversine_km计算球面距离。未安装PostGIS，不宣称椭球测地线或复杂多边形能力。"}
