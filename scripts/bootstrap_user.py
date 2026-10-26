"""Create the initial administrator; never print the local password or reset existing users."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password  # noqa: E402


def main():
    settings = get_settings()
    if len(settings.bootstrap_admin_password) < 12:
        raise SystemExit("Set BOOTSTRAP_ADMIN_PASSWORD to at least 12 characters in .env")
    with SessionLocal() as session:
        if session.scalar(select(User).where(User.username == "admin")):
            print("Administrator already exists; password was not changed.")
            return
        session.add(User(username="admin", display_name="系统管理员", role="admin",
                         password_hash=hash_password(settings.bootstrap_admin_password), is_active=True))
        session.commit()
    print("Administrator created. Retrieve its password from BOOTSTRAP_ADMIN_PASSWORD in local .env.")


if __name__ == "__main__":
    main()
