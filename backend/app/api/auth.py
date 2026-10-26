import secrets

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.common import audit, row_dict
from app.dependencies import CurrentUser, Db
from app.models import User
from app.schemas import LoginRequest
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["身份认证"])
# Equal-cost password check prevents username enumeration by response timing.
_dummy_hash = hash_password(secrets.token_urlsafe(32))


def public_user(user: User) -> dict:
    return row_dict(user, exclude=("password_hash",))


@router.post("/login")
def login(body: LoginRequest, db: Db) -> dict:
    user = db.scalar(select(User).where(User.username == body.username))
    valid = verify_password(body.password, user.password_hash if user else _dummy_hash)
    if not user or not valid or not user.is_active:
        raise HTTPException(401, "用户名或密码错误", headers={"WWW-Authenticate": "Bearer"})
    audit(db, user.id, "auth.login", "user", user.id)
    db.commit()
    return {"access_token": create_access_token(user.id), "token_type": "bearer", "user": public_user(user)}


@router.get("/me")
def me(user: CurrentUser) -> dict:
    return public_user(user)
