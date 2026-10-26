from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AuditLog


def row_dict(instance: Any, *, exclude: tuple[str, ...] = ()) -> dict:
    return {column.name: getattr(instance, column.name) for column in instance.__table__.columns if column.name not in exclude}


def audit(db: Session, user_id: int, action: str, entity_type: str, entity_id: int | None = None, details: dict | None = None) -> None:
    db.add(AuditLog(user_id=user_id, action=action, entity_type=entity_type, entity_id=str(entity_id) if entity_id is not None else None, details=details or {}))


def commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "数据冲突：记录已存在，或关联数据/约束不满足") from None


def flush(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "数据冲突：记录已存在，或关联数据/约束不满足") from None


def paginate(db: Session, query: Any, page: int, page_size: int) -> dict:
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.execute(query.offset((page - 1) * page_size).limit(page_size)).mappings().all()
    return {"items": [dict(row) for row in rows], "total": total, "page": page, "page_size": page_size}
