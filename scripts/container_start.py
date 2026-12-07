"""Container startup with migration, grants, bootstrap and two API workers."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT / "backend")
subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
from sqlalchemy import text  # noqa: E402

from app.db import engine  # noqa: E402
from app.services.sql_guard import ALLOWED_VIEWS  # noqa: E402

with engine.begin() as connection:
    for view in sorted(ALLOWED_VIEWS):
        connection.execute(text(f"GRANT SELECT ON public.{view} TO ocean_reader"))
subprocess.run([sys.executable, str(ROOT / "scripts" / "bootstrap_user.py")], check=True)
os.execv(
    sys.executable,
    [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--workers",
        "2",
    ],
)
