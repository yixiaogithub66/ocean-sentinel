"""Restore a real backup into a newly created disposable database, verify, then remove it."""
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
import psycopg  # noqa: E402
from psycopg import sql  # noqa: E402
from local_database import pg_tool, read_env  # noqa: E402

values = read_env()
name = f"ocean_restore_check_{datetime.now(UTC):%Y%m%d%H%M%S}"
backup = ROOT / ".local" / "backups" / f"{name}.dump"
subprocess.run([sys.executable, str(ROOT / "scripts" / "backup_database.py"), "--output", str(backup)], check=True)
admin = dict(host="127.0.0.1", port=55432, user="ocean_owner", password=values["PG_ADMIN_PASSWORD"])
with psycopg.connect(**admin, dbname="postgres", autocommit=True) as connection:
    if connection.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).fetchone():
        raise SystemExit("Refusing to replace an existing database")
    connection.execute(sql.SQL("CREATE DATABASE {} OWNER ocean_app").format(sql.Identifier(name)))
try:
    subprocess.run([pg_tool("pg_restore"), "--host", "127.0.0.1", "--port", "55432", "--username", "ocean_app",
                    "--dbname", name, "--no-owner", "--no-acl", "--exit-on-error", str(backup)],
                   env={**os.environ, "PGPASSWORD": values["APP_DB_PASSWORD"]}, check=True)
    comparison = {}
    for database in ("ocean_sentinel", name):
        with psycopg.connect(**admin, dbname=database) as connection:
            row = connection.execute("SELECT count(*), min(observed_on), max(observed_on), sum(sst)::numeric(20,4) FROM observations").fetchone()
            comparison["original" if database == "ocean_sentinel" else "restored"] = [str(value) for value in row]
    assert comparison["original"] == comparison["restored"]
    evidence = {"captured_at": datetime.now(UTC).isoformat(), "passed": True, "format": "PostgreSQL custom archive",
                "backup_bytes": backup.stat().st_size, "verification": comparison,
                "checked_columns": ["observation_count", "earliest_date", "latest_date", "sum_sst"],
                "target": "new isolated disposable database; removed after verification"}
    (ROOT / "docs" / "evidence" / "backup-restore.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False))
finally:
    # This exact name was checked absent and created by this invocation.
    with psycopg.connect(**admin, dbname="postgres", autocommit=True) as connection:
        connection.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
