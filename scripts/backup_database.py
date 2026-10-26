"""Create a PostgreSQL custom-format logical backup without exposing credentials."""
import argparse
from datetime import UTC, datetime
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
from app.config import get_settings  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from local_database import pg_tool  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    target = args.output or ROOT / ".local" / "backups" / f"ocean-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.dump"
    if target.suffix.lower() not in {".dump", ".backup"}:
        raise SystemExit("Use .dump or .backup so database backups are always excluded by .gitignore.")
    if target.exists():
        raise SystemExit("Backup already exists; select another output path.")
    target.parent.mkdir(parents=True, exist_ok=True)
    url = make_url(get_settings().database_url)
    child_env = {**os.environ, "PGPASSWORD": url.password or ""}
    temporary = target.with_name(target.name + ".partial")
    try:
        subprocess.run([pg_tool("pg_dump"), "--host", url.host or "127.0.0.1", "--port", str(url.port or 5432),
                        "--username", url.username or "", "--dbname", url.database or "", "--format=custom",
                        "--no-owner", "--no-acl", "--file", str(temporary)], env=child_env, check=True)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"Backup created: {target.name} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
