"""Export and verify SQL deliveries against Alembic in disposable PostgreSQL 17.

The default check is offline. --database also restores the committed deliveries.
--refresh regenerates both deliveries and their evidence after real verification.
No configured application database or Docker Compose service is accessed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Self
from uuid import uuid4

from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
INIT = ROOT / "database/init.sql"
SCHEMA = ROOT / "database/schema.sql"
EVIDENCE = ROOT / "docs/evidence/sql-initialization.json"
IMAGE = "postgres:17"
REFERENCE_COLUMNS = {
    "sea_areas": "id, name, code, description",
    "data_sources": "id, name, code, url, description, license",
    "alert_rules": "id, name, metric, operator, threshold, severity, is_active, created_by",
    "ingestion_watermarks": (
        "id, source_id, latest_complete_date, last_attempted_date, "
        "last_success_at, last_error, revision_count"
    ),
}
REFERENCE_COUNTS = {"sea_areas": 4, "data_sources": 1, "alert_rules": 2, "ingestion_watermarks": 1}


def canonical_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def checksum(text: str) -> str:
    return hashlib.sha256(canonical_text(text).encode("utf-8")).hexdigest()


def read_text(path: Path) -> str:
    return canonical_text(path.read_text(encoding="utf-8"))


def normalized_dump(text: str) -> str:
    """Remove only pg_dump version comments and random psql restriction keys."""
    return "\n".join(
        line for line in canonical_text(text).splitlines()
        if not line.startswith((
            "-- Dumped from database version ",
            "-- Dumped by pg_dump version ",
            "\\restrict ",
            "\\unrestrict ",
        ))
    ).strip() + "\n"


def run(
    args: list[str], *, env: dict[str, str] | None = None, input_text: str | None = None
) -> str:
    result = subprocess.run(
        args, cwd=BACKEND, env=env, input=input_text.encode("utf-8") if input_text else None,
        capture_output=True, check=False,
    )
    if result.returncode:
        raise RuntimeError(
            f"{Path(args[0]).name} failed ({result.returncode}): "
            + result.stderr.decode("utf-8", errors="replace")
        )
    return result.stdout.decode("utf-8")


def migration_state() -> tuple[str, dict[str, str]]:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    head = ScriptDirectory.from_config(config).get_current_head()
    if head is None:
        raise RuntimeError("Alembic has no head revision")
    sources = sorted((BACKEND / "alembic").rglob("*.py"))
    sources.extend([BACKEND / "app/db.py", BACKEND / "app/models.py"])
    return head, {path.relative_to(ROOT).as_posix(): checksum(read_text(path)) for path in sources}


def migration_env(database_url: str, password: str = "") -> dict[str, str]:
    return {
        **os.environ,
        "DATABASE_URL": database_url,
        "SQL_READONLY_DATABASE_URL": database_url,
        "SECRET_KEY": secrets.token_urlsafe(40),
        "DEEPSEEK_API_KEY": "",
        "PGPASSWORD": password,
        "PGCLIENTENCODING": "UTF8",
        "PYTHONIOENCODING": "utf-8",
    }


def export_init() -> str:
    exported = canonical_text(run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        env=migration_env("postgresql+psycopg://postgres@127.0.0.1:1/sql_assets_offline"),
    ))
    return "\n".join(line.rstrip() for line in exported.splitlines()).strip() + "\n"


def check_assets(head: str, sources: dict[str, str], generated_init: str) -> dict:
    evidence = json.loads(read_text(EVIDENCE))
    checks = {
        "successful_database_verification": evidence.get("passed") is True,
        "revision_is_current": evidence.get("revision") == head,
        "migration_sources_unchanged": evidence.get("migration_sha256") == sources,
        "init_matches_offline_export": read_text(INIT) == generated_init,
        "init_matches_evidence": evidence.get("init_sha256") == checksum(read_text(INIT)),
        "schema_matches_evidence": evidence.get("schema_sha256") == checksum(read_text(SCHEMA)),
        "schema_matches_verified_structure": (
            evidence.get("normalized_schema_sha256") == checksum(normalized_dump(read_text(SCHEMA)))
        ),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(
            "SQL deliveries are stale or unverified: " + ", ".join(failed)
            + ". Run scripts/verify_sql_assets.py --refresh with the backend Python."
        )
    return checks


class DisposablePostgres:
    def __init__(self) -> None:
        self.container = ""
        self.password = secrets.token_urlsafe(32)
        self.port = 0

    def __enter__(self) -> Self:
        try:
            self.container = run([
                "docker", "run", "--rm", "--detach", "--name", f"ocean-sql-assets-{uuid4().hex}",
                "--tmpfs", "/var/lib/postgresql/data:rw", "--env", "POSTGRES_PASSWORD",
                "--env", "POSTGRES_INITDB_ARGS=--encoding=UTF8 --locale=C.UTF-8",
                "--publish", "127.0.0.1::5432", IMAGE,
            ], env={**os.environ, "POSTGRES_PASSWORD": self.password}).strip()
            if not re.fullmatch(r"[0-9a-f]{64}", self.container):
                raise RuntimeError("Docker did not return a container ID")
            binding = run(["docker", "port", self.container, "5432/tcp"]).strip()
            self.port = int(binding.rsplit(":", 1)[1])
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                ready = subprocess.run(
                    ["docker", "exec", self.container, "pg_isready", "-q", "-h", "127.0.0.1", "-U", "postgres"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
                )
                if ready.returncode == 0:
                    return self
                time.sleep(0.5)
            raise RuntimeError("Disposable PostgreSQL did not become ready within 45 seconds")
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *_: object) -> None:
        if self.container:
            run(["docker", "stop", "--time", "1", self.container])
            self.container = ""

    def create_database(self, name: str) -> None:
        run([
            "docker", "exec", self.container, "createdb", "-U", "postgres",
            "--template=template0", "--encoding=UTF8", name,
        ])

    def restore(self, name: str, text: str) -> None:
        run([
            "docker", "exec", "--interactive", self.container, "psql", "--no-psqlrc",
            "--set", "ON_ERROR_STOP=1", "-U", "postgres", "--dbname", name,
        ], input_text=text)

    def dump(self, name: str) -> str:
        return normalized_dump(run([
            "docker", "exec", self.container, "pg_dump", "-U", "postgres", "--dbname", name,
            "--schema-only", "--no-owner", "--no-acl",
        ]))

    def inspect(self, name: str) -> dict:
        import psycopg
        from psycopg import sql
        from psycopg.rows import dict_row

        with psycopg.connect(
            host="127.0.0.1", port=self.port, user="postgres", password=self.password,
            dbname=name, row_factory=dict_row, autocommit=True,
        ) as connection:
            def rows(statement: str) -> list[dict]:
                return connection.execute(statement).fetchall()

            tables = [item["tablename"] for item in rows(
                "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
            )]
            row_counts = {
                table: connection.execute(sql.SQL("SELECT count(*) AS n FROM public.{}").format(
                    sql.Identifier(table)
                )).fetchone()["n"] for table in tables
            }
            reference_rows = {
                table: rows(f"SELECT {columns} FROM public.{table} ORDER BY id")
                for table, columns in REFERENCE_COLUMNS.items()
            }
            return {
                "server_version": rows("SHOW server_version")[0]["server_version"],
                "server_version_num": int(rows("SHOW server_version_num")[0]["server_version_num"]),
                "revision": [row["version_num"] for row in rows("SELECT version_num FROM alembic_version")],
                "business_tables": [table for table in tables if table != "alembic_version"],
                "views": [row["viewname"] for row in rows(
                    "SELECT viewname FROM pg_views WHERE schemaname='public' ORDER BY viewname"
                )],
                "triggers": rows(
                    "SELECT c.relname AS table_name, t.tgname AS trigger_name "
                    "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
                    "JOIN pg_namespace n ON n.oid=c.relnamespace "
                    "WHERE n.nspname='public' AND NOT t.tgisinternal ORDER BY c.relname,t.tgname"
                ),
                "functions": [row["signature"] for row in rows(
                    "SELECT p.oid::regprocedure::text AS signature FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "WHERE n.nspname='public' ORDER BY signature"
                )],
                "haversine_explicit_execute_grants": rows(
                    "SELECT a.grantee::regrole::text AS role_name FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "CROSS JOIN LATERAL aclexplode(p.proacl) a "
                    "WHERE n.nspname='public' AND p.proname='ocean_haversine_km' "
                    "AND a.privilege_type='EXECUTE' "
                    "AND a.grantee::regrole::text IN ('ocean_app','ocean_reader') ORDER BY role_name"
                ),
                "row_counts": row_counts,
                "reference_rows": reference_rows,
            }


def verify_database(head: str, init_sql: str, snapshot: str | None) -> tuple[str, dict]:
    with DisposablePostgres() as database:
        database.restore("postgres", "CREATE ROLE ocean_app NOLOGIN; CREATE ROLE ocean_reader NOLOGIN;")
        for name in ("sql_assets_init", "sql_assets_migrations", "sql_assets_snapshot", "sql_assets_dump_restore"):
            database.create_database(name)
        database.restore("sql_assets_init", init_sql)
        run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env=migration_env(
                f"postgresql+psycopg://postgres@127.0.0.1:{database.port}/sql_assets_migrations",
                database.password,
            ),
        )
        migrated_dump = database.dump("sql_assets_migrations")
        if database.dump("sql_assets_init") != migrated_dump:
            raise RuntimeError("init.sql and Alembic produced different PostgreSQL structures")
        if snapshot is not None and normalized_dump(snapshot) != migrated_dump:
            raise RuntimeError("schema.sql differs from a fresh Alembic database")
        database.restore("sql_assets_snapshot", snapshot or migrated_dump)
        database.restore("sql_assets_dump_restore", migrated_dump)
        # PostgreSQL can rewrite CHECK/partial-index expressions on a dump restore.
        # Compare both restored structures after the same round trip.
        if database.dump("sql_assets_snapshot") != database.dump("sql_assets_dump_restore"):
            raise RuntimeError("schema.sql did not restore the verified structure")
        initialized = database.inspect("sql_assets_init")
        migrated = database.inspect("sql_assets_migrations")
        restored = database.inspect("sql_assets_snapshot")
        if initialized != migrated:
            raise RuntimeError("init.sql and Alembic produced different reference data or catalog objects")
        if initialized["server_version_num"] // 10000 != 17:
            raise RuntimeError("SQL deliveries must be verified on PostgreSQL 17")
        if initialized["revision"] != [head]:
            raise RuntimeError("Initialized database is not at the current Alembic head")
        if initialized["haversine_explicit_execute_grants"] != [
            {"role_name": "ocean_app"}, {"role_name": "ocean_reader"}
        ]:
            raise RuntimeError("Runtime conditional Haversine grants were not applied")
        if any(initialized["row_counts"][table] != count for table, count in REFERENCE_COUNTS.items()):
            raise RuntimeError("Reference row counts differ from the supplied seed dictionaries")
        empty_tables = set(initialized["business_tables"]) - REFERENCE_COUNTS.keys()
        if any(initialized["row_counts"][table] for table in empty_tables):
            raise RuntimeError("A fresh initialization unexpectedly contains business or observation data")
        if any(restored["row_counts"].values()):
            raise RuntimeError("The structure-only snapshot unexpectedly contains data")
        if {row["name"] for row in initialized["reference_rows"]["sea_areas"]} != {
            "渤海邻域", "黄海邻域", "东海邻域", "南海邻域"
        }:
            raise RuntimeError("UTF-8 Chinese sea-area reference text did not round-trip")
        return migrated_dump, {
            "postgres_image": IMAGE,
            "postgres_image_id": run(["docker", "inspect", database.container, "--format", "{{.Image}}"]).strip(),
            "pg_dump_version": run(["docker", "exec", database.container, "pg_dump", "--version"]).strip(),
            "server_version": initialized["server_version"],
            "server_version_num": initialized["server_version_num"],
            "storage": "disposable container, --rm, tmpfs /var/lib/postgresql/data",
            "init_vs_alembic_structure_equal": True,
            "init_vs_alembic_reference_data_equal": True,
            "snapshot_vs_alembic_structure_equal": True,
            "snapshot_restore_structure_equal": True,
            "snapshot_contains_no_data": True,
            "actual_init_revision": initialized["revision"][0],
            "actual_alembic_revision": migrated["revision"][0],
            "business_table_count": len(initialized["business_tables"]),
            "view_count": len(initialized["views"]),
            "trigger_count": len(initialized["triggers"]),
            "function_count": len(initialized["functions"]),
            "business_tables": initialized["business_tables"],
            "views": initialized["views"],
            "triggers": initialized["triggers"],
            "functions": initialized["functions"],
            "haversine_explicit_execute_grants": initialized["haversine_explicit_execute_grants"],
            "init_row_counts": initialized["row_counts"],
            "alembic_row_counts": migrated["row_counts"],
            "reference_rows": initialized["reference_rows"],
            "empty_business_tables": sorted(empty_tables),
            "observation_count": initialized["row_counts"]["observations"],
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", action="store_true", help="Restore and compare all deliveries in disposable PostgreSQL 17")
    parser.add_argument("--refresh", action="store_true", help="Regenerate SQL and evidence after disposable-database verification")
    args = parser.parse_args()
    head, sources = migration_state()
    generated_init = export_init()
    if not args.refresh:
        check_assets(head, sources, generated_init)
    if args.database or args.refresh:
        schema, actual = verify_database(
            head, generated_init if args.refresh else read_text(INIT),
            None if args.refresh else read_text(SCHEMA),
        )
        if args.refresh:
            evidence = {
                "passed": True,
                "empty_database_initialization": True,
                "reference_text_utf8": True,
                "revision": head,
                "captured_at": datetime.now(UTC).isoformat(),
                "migration_sha256": sources,
                "init_sha256": checksum(generated_init),
                "schema_sha256": checksum(schema),
                "normalized_schema_sha256": checksum(normalized_dump(schema)),
                "init_normalization": ["trailing line whitespace", "single final newline", "CRLF/LF"],
                "dump_normalization": ["pg_dump version comments", "random psql restrict/unrestrict keys", "CRLF/LF"],
                "verification": actual,
            }
            INIT.write_text(generated_init, encoding="utf-8", newline="\n")
            SCHEMA.write_text(schema, encoding="utf-8", newline="\n")
            EVIDENCE.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
            check_assets(head, sources, generated_init)
        print(json.dumps({
            "passed": True, "revision": head, "database_verification": True,
            "business_tables": actual["business_table_count"], "views": actual["view_count"],
            "triggers": actual["trigger_count"], "functions": actual["function_count"],
            "observations": actual["observation_count"],
        }))
    else:
        print(json.dumps({"passed": True, "revision": head, "offline_freshness_check": True}))


if __name__ == "__main__":
    main()
