"""Provision an isolated loopback-only PostgreSQL cluster without admin privileges.

Does not use or alter the system PostgreSQL service. Credentials are never printed.
"""
from __future__ import annotations

import argparse
import os
import secrets
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
ENV = ROOT / ".env"


def read_env() -> dict[str, str]:
    if not ENV.exists():
        return {}
    return dict(line.split("=", 1) for line in ENV.read_text(encoding="utf-8").splitlines()
                if "=" in line and not line.startswith("#"))


def ensure_env() -> dict[str, str]:
    current = read_env()
    for key in ("SECRET_KEY", "PG_ADMIN_PASSWORD", "APP_DB_PASSWORD", "READONLY_DB_PASSWORD", "BOOTSTRAP_ADMIN_PASSWORD"):
        if not current.get(key, "").strip() or current[key].startswith("CHANGE_ME"):
            current[key] = secrets.token_urlsafe(32)
    for key, username, password_key in (("DATABASE_URL", "ocean_app", "APP_DB_PASSWORD"), ("SQL_READONLY_DATABASE_URL", "ocean_reader", "READONLY_DB_PASSWORD")):
        if not current.get(key, "").strip() or "CHANGE_ME" in current[key]:
            current[key] = f"postgresql+psycopg://{username}:{current[password_key]}@127.0.0.1:55432/ocean_sentinel"
    defaults = {
        "DEEPSEEK_API_KEY": "",
        "DEEPSEEK_BASE_URL": "https://api.deepseek.com",
        "DEEPSEEK_MODEL": "deepseek-flash",
        "SQL_MAX_ROWS": "500",
        "SQL_TIMEOUT_MS": "5000",
        "BOOTSTRAP_ADMIN_USERNAME": "admin",
    }
    for key, value in defaults.items():
        current.setdefault(key, value)
    ENV.write_text("# Local credentials; ignored by Git. Do not share this file.\n" + "\n".join(f"{k}={v}" for k, v in current.items()) + "\n", encoding="utf-8")
    return current


def pg_tool(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    psql = shutil.which("psql")
    candidates = [Path(psql).parent] if psql else []
    candidates += [Path("D:/PostgreSQL/bin"), Path("C:/Program Files/PostgreSQL/17/bin")]
    for folder in candidates:
        target = folder / (name + ".exe" if os.name == "nt" else name)
        if target.exists():
            return str(target)
    raise SystemExit(f"PostgreSQL executable not found: {name}. Add the PostgreSQL bin directory to PATH.")


def start_cluster(values: dict[str, str]) -> None:
    LOCAL.mkdir(exist_ok=True)
    cluster = LOCAL / "postgres"
    if not (cluster / "PG_VERSION").exists():
        secret_file = LOCAL / "init-password.tmp"
        secret_file.write_text(values["PG_ADMIN_PASSWORD"], encoding="utf-8")
        try:
            subprocess.run([pg_tool("initdb"), "-D", str(cluster), "-U", "ocean_owner", "--encoding=UTF8", "--locale=C", "--auth=scram-sha-256", "--pwfile", str(secret_file)], check=True)
        finally:
            secret_file.unlink(missing_ok=True)
    status = subprocess.run([pg_tool("pg_ctl"), "-D", str(cluster), "status"], capture_output=True)
    if status.returncode:
        subprocess.run([pg_tool("pg_ctl"), "-D", str(cluster), "-l", str(LOCAL / "postgres.log"), "-o", "-p 55432 -h 127.0.0.1", "-w", "start"], check=True)
    print("Isolated PostgreSQL is running at 127.0.0.1:55432.")


def provision(values: dict[str, str], grant_views: bool = False) -> None:
    import psycopg
    from psycopg import sql
    admin = dict(host="127.0.0.1", port=55432, user="ocean_owner", password=values["PG_ADMIN_PASSWORD"])
    with psycopg.connect(**admin, dbname="postgres", autocommit=True) as conn:
        for name, password in (("ocean_app", values["APP_DB_PASSWORD"]), ("ocean_reader", values["READONLY_DB_PASSWORD"])):
            if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (name,)).fetchone():
                conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION").format(sql.Identifier(name), sql.Literal(password)))
        for dbname in ("ocean_sentinel", "ocean_sentinel_test"):
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname=%s", (dbname,)).fetchone():
                conn.execute(sql.SQL("CREATE DATABASE {} OWNER ocean_app").format(sql.Identifier(dbname)))
        conn.execute("ALTER ROLE ocean_reader SET default_transaction_read_only = on")
        conn.execute("ALTER ROLE ocean_reader SET statement_timeout = '5s'")
        conn.execute("ALTER ROLE ocean_reader SET idle_in_transaction_session_timeout = '10s'")
    for dbname in ("ocean_sentinel", "ocean_sentinel_test"):
        with psycopg.connect(**admin, dbname=dbname, autocommit=True) as conn:
            conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
            conn.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM ocean_reader")
            conn.execute("GRANT USAGE ON SCHEMA public TO ocean_reader")
            if grant_views:
                views = (
                    "v_observations",
                    "v_latest_observations",
                    "v_alerts",
                    "v_forecasts",
                    "v_area_daily",
                    "v_forecast_grid_summary",
                    "v_mhw_events",
                )
                for view in views:
                    if conn.execute("SELECT to_regclass(%s)", (f"public.{view}",)).fetchone()[0]:
                        conn.execute(sql.SQL("GRANT SELECT ON {} TO ocean_reader").format(sql.Identifier(view)))
    print("Application/test databases and restricted query role are ready.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--grant-views", action="store_true")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args()
    if args.stop:
        subprocess.run([pg_tool("pg_ctl"), "-D", str(LOCAL / "postgres"), "-m", "fast", "-w", "stop"], check=True)
        return
    values = ensure_env()
    start_cluster(values)
    provision(values, args.grant_views)


if __name__ == "__main__":
    main()
