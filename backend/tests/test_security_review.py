"""Independent regression cases from the second engineering review.

No destructive statements run against an application database. Parser cases are
pure; provisioning cases use temporary files and synthetic credentials only.
"""
import importlib.util
import json
import subprocess
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import ai_query
from app.services.sql_guard import UnsafeSQL, validate_sql

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("table,column", [("pg_roles", "rolname"), ("users", "password_hash")])
def test_nested_cte_alias_cannot_authorize_an_outer_physical_table(table, column):
    payload = (
        f"SELECT {column} FROM {table} CROSS JOIN "
        f"(WITH {table} AS (SELECT * FROM v_observations) "
        f"SELECT count(*) FROM {table}) q"
    )
    with pytest.raises(UnsafeSQL):
        validate_sql(payload)


def test_authorized_exists_subquery_is_allowed():
    sql = "SELECT * FROM v_observations WHERE EXISTS (SELECT 1 FROM v_latest_observations)"
    assert "LIMIT" in validate_sql(sql)


def load_local_database_module():
    spec = importlib.util.spec_from_file_location("review_local_database", ROOT / "scripts" / "local_database.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_env_example_placeholders_are_replaced_during_setup(tmp_path, monkeypatch):
    module = load_local_database_module()
    target = tmp_path / ".env"
    target.write_text((ROOT / ".env.example").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(module, "ENV", target)
    values = module.ensure_env()
    for key in ("SECRET_KEY", "PG_ADMIN_PASSWORD", "APP_DB_PASSWORD", "READONLY_DB_PASSWORD", "BOOTSTRAP_ADMIN_PASSWORD"):
        assert len(values[key]) >= 32
        assert "CHANGE_ME" not in values[key]
    assert "CHANGE_ME" not in values["DATABASE_URL"]
    assert "CHANGE_ME" not in values["SQL_READONLY_DATABASE_URL"]


def test_setup_preserves_existing_nonplaceholder_credentials(tmp_path, monkeypatch):
    module = load_local_database_module()
    target = tmp_path / ".env"
    credential = "synthetic-test-credential-only-1234567890"
    target.write_text(f"SECRET_KEY={credential}\nDEEPSEEK_API_KEY=synthetic-not-real-key\n", encoding="utf-8")
    monkeypatch.setattr(module, "ENV", target)
    values = module.ensure_env()
    assert values["SECRET_KEY"] == credential
    assert values["DEEPSEEK_API_KEY"] == "synthetic-not-real-key"


def test_same_database_principal_cannot_pass_by_changing_dsn_query(monkeypatch):
    settings = SimpleNamespace(
        database_url="postgresql+psycopg://ocean_app:synthetic@127.0.0.1/test",
        sql_readonly_database_url="postgresql+psycopg://ocean_app:synthetic@127.0.0.1/test?application_name=readonly",
    )
    monkeypatch.setattr(ai_query, "get_settings", lambda: settings)
    monkeypatch.setattr(ai_query, "create_engine", lambda *args, **kwargs: object())
    ai_query.query_engine.cache_clear()
    try:
        with pytest.raises(ai_query.ProviderUnavailable):
            ai_query.query_engine()
    finally:
        ai_query.query_engine.cache_clear()


def test_database_backups_cannot_be_accidentally_staged():
    result = subprocess.run(
        ["git", "check-ignore", "docs/security-review-example.dump"], cwd=ROOT,
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, "Logical database dumps contain user hashes and query history and must be ignored"


@pytest.mark.parametrize("value", [float("nan"), float("inf"), Decimal("NaN"), Decimal("1e1000")])
def test_nonfinite_database_result_is_json_safe(value):
    # PostgreSQL accepts SELECT 'NaN'::double precision FROM an authorized view.
    # Strict HTTP JSON serialization must not turn that read-only query into HTTP 500.
    json.dumps(ai_query._json_value(value), allow_nan=False)
