"""Record real, bounded PostgreSQL query-security probes without credentials.

The pg_sleep and UPDATE-WHERE-false statements test the dedicated database role
directly. They do not pass through, or weaken, the application's SQL allowlist.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import DBAPIError  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.services.ai_query import execute_readonly, query_engine  # noqa: E402
from app.services.sql_guard import UnsafeSQL, validate_sql  # noqa: E402


def rejected_probe(sql: str, expected_codes: set[str]) -> dict:
    started = time.perf_counter()
    with query_engine().connect() as connection:
        try:
            connection.execute(text(sql)).all()
        except DBAPIError as exc:
            code = getattr(exc.orig, "sqlstate", None)
            if code not in expected_codes:
                raise AssertionError(f"Unexpected SQLSTATE {code} in controlled security probe") from None
            return {"sql": sql, "rejected": True, "sqlstate": code,
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 2)}
    raise AssertionError("A query that must be rejected unexpectedly succeeded")


def main() -> None:
    settings = get_settings()
    evidence: dict = {
        "captured_at": datetime.now(UTC).isoformat(),
        "scope": "Actual configured read-only PostgreSQL role; controlled probes, no model invocation",
        "probes": {},
    }
    with query_engine().connect() as connection:
        evidence["role"] = connection.scalar(text("SELECT current_user"))
        evidence["default_transaction_read_only"] = connection.scalar(text("SHOW default_transaction_read_only"))
        evidence["role_statement_timeout"] = connection.scalar(text("SHOW statement_timeout"))
        available_rows = connection.scalar(text("SELECT COUNT(*) FROM public.v_observations"))
    assert evidence["default_transaction_read_only"] == "on"
    assert available_rows > settings.sql_max_rows, "Import real observations before recording truncation evidence"
    evidence["probes"]["base_user_table_denied"] = rejected_probe("SELECT COUNT(*) FROM public.users", {"42501"})
    evidence["probes"]["write_denied"] = rejected_probe(
        "UPDATE public.observations SET sst=sst WHERE false", {"25006", "42501"},
    )
    evidence["probes"]["role_default_timeout"] = {
        **rejected_probe("SELECT pg_sleep(6)", {"57014"}),
        "method": "Direct dedicated-role probe of its default 5-second statement_timeout. AI SQL policy rejects pg_sleep before execution.",
    }
    result = execute_readonly("SELECT point_id,observed_on,sst FROM v_observations ORDER BY id")
    assert result["row_count"] == settings.sql_max_rows and result["truncated"] is True
    evidence["probes"]["application_result_bound"] = {
        "available_observations": available_rows, "configured_max_rows": settings.sql_max_rows,
        "returned_rows": result["row_count"], "truncated": result["truncated"],
        "executed_sql": result["executed_sql"], "columns": result["columns"],
        "sample_rows": result["rows"][:3], "elapsed_ms": result["elapsed_ms"],
        "method": "The guard adds max_rows+1 outer LIMIT; the executor fetches one sentinel row then returns at most max_rows.",
    }
    nonfinite = execute_readonly(
        "SELECT 'NaN'::double precision AS nan_value,'Infinity'::double precision AS infinity_value,"
        "'NaN'::numeric AS numeric_nan FROM (SELECT COUNT(*) FROM v_observations) q"
    )
    json.dumps(nonfinite, allow_nan=False)
    assert nonfinite["row_count"] == 1
    evidence["probes"]["nonfinite_result_json"] = {
        "columns": nonfinite["columns"], "rows": nonfinite["rows"], "strict_json_serialization": "passed",
        "method": "Nonfinite database numeric values are converted before strict HTTP JSON serialization; they are query constants, not ocean observations.",
    }
    catalog_attack = "SELECT count(*) FROM pg_roles CROSS JOIN (WITH pg_roles AS (SELECT * FROM v_observations) SELECT count(*) FROM pg_roles) q"
    try:
        validate_sql(catalog_attack)
    except UnsafeSQL:
        evidence["probes"]["nested_cte_catalog_attack"] = {"sql": catalog_attack, "ast_rejected": True}
    else:
        raise AssertionError("Nested CTE scope attack bypassed the semantic-view allowlist")
    exists_query = "SELECT point_id FROM v_observations WHERE EXISTS (SELECT 1 FROM v_latest_observations) LIMIT 1"
    accepted = execute_readonly(exists_query)
    assert accepted["row_count"] == 1
    evidence["probes"]["authorized_exists"] = {"sql": exists_query, "executed": True, "row_count": 1}
    target = ROOT / "docs" / "evidence" / "query-security.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(evidence, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"security_verification": "passed", "probes": len(evidence["probes"]), "evidence": "docs/evidence/query-security.json"}))


if __name__ == "__main__":
    main()
