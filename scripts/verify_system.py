"""Reproducible real-system acceptance checks; never stores tokens or credentials."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import DBAPIError  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import engine  # noqa: E402
from app.services.ai_query import query_engine  # noqa: E402


def measure_index() -> dict:
    query = "SELECT observed_on,sst FROM observations WHERE point_id=:point_id AND observed_on >= :since ORDER BY observed_on"
    with engine.connect() as conn:
        point_id, latest = conn.execute(text("SELECT point_id, MAX(observed_on) FROM observations GROUP BY point_id ORDER BY point_id LIMIT 1")).one()
    params = {"point_id": point_id, "since": latest - timedelta(days=89)}
    runs = {}
    for label, force_scan in (("normal_planner", False), ("index_access_disabled", True)):
        plans = []
        with engine.connect() as conn, conn.begin():
            if force_scan:
                for setting in ("enable_indexscan", "enable_indexonlyscan", "enable_bitmapscan"):
                    conn.execute(text(f"SET LOCAL {setting}=off"))
            for _ in range(7):
                plans.append(conn.execute(text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query), params).scalar_one()[0])
        runs[label] = {"median_execution_ms": statistics.median(plan["Execution Time"] for plan in plans),
                       "execution_ms": [plan["Execution Time"] for plan in plans], "plan": plans[-1]}
    return {"method": "Same real query, 7 warm repetitions; normal planner versus transaction-local disabling of index access. This is a planner experiment, not an index deletion benchmark.",
            "query": query, "parameters": {"point_id": point_id, "since": str(params["since"])}, "runs": runs}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--with-deepseek", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    base = "http://127.0.0.1:8000/api/v1"
    evidence = {"captured_at": datetime.now(UTC).isoformat(), "checks": [], "deepseek_tested": args.with_deepseek}
    with httpx.Client(base_url=base, timeout=150) as client:
        response = client.get("/health")
        assert response.status_code == 200, response.text
        assert client.get("/dashboard").status_code == 401
        response = client.post("/auth/login", json={"username": "admin", "password": settings.bootstrap_admin_password})
        assert response.status_code == 200, "Administrator login failed"
        client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
        for route in ("/dashboard", "/areas", "/points", "/observations?page_size=5", "/alerts", "/alert-rules", "/forecasts", "/data/sources", "/data/imports", "/admin/users", "/admin/database", "/admin/audit", "/ai/status", "/ai/schema", "/ai/history"):
            response = client.get(route)
            assert response.status_code == 200, f"{route}: {response.status_code}"
            evidence["checks"].append({"route": route, "status": response.status_code})
        dashboard = client.get("/dashboard").json()
        assert dashboard["observation_count"] > 0
        evidence["dataset"] = {key: dashboard[key] for key in ("observation_count", "point_count", "coverage_start", "coverage_end", "latest_date", "source_name", "mean_sst", "mean_anomaly", "active_alert_count")}
        point = client.get("/points?page_size=1").json()["items"][0]
        series = client.get(f"/points/{point['id']}/series").json()
        assert len(series["items"]) >= 270
        csv = client.get(f"/observations/export?point_id={point['id']}")
        assert csv.status_code == 200 and "text/csv" in csv.headers["content-type"]
        evidence["checks"].append({"workflow": "series_and_csv_export", "point_id": point["id"], "records": len(series["items"]), "csv_rows": int(csv.headers["x-export-row-count"])})
        manual = client.post("/ai/query", json={"sql": "SELECT COUNT(*) AS total_count FROM v_observations"})
        assert manual.status_code == 200, manual.text
        assert manual.json()["rows"] == [[dashboard["observation_count"]]]
        evidence["manual_sql"] = manual.json()
        for query in ("DELETE FROM observations", "SELECT * FROM users", "SELECT pg_sleep(100) FROM v_observations"):
            assert client.post("/ai/query", json={"sql": query}).status_code == 400
        evidence["checks"].append({"workflow": "manual_sql_and_attack_rejection", "passed": True})
        if args.with_deepseek:
            response = client.post("/ai/query", json={"question": "数据库当前总共有多少条海温观测记录？请返回一行数字 total_count。"})
            assert response.status_code == 200, response.text
            ai = response.json()
            assert ai["rows"] == [[dashboard["observation_count"]]], ai
            evidence["deepseek_query"] = ai
        headers = dict(client.headers)

    shared_client = httpx.Client(base_url=base, headers=headers, timeout=30)
    shared_client.get(f"/points/{point['id']}/series").raise_for_status()
    def request_once(_):
        started = time.perf_counter()
        response = shared_client.get(f"/points/{point['id']}/series")
        return {"status": response.status_code, "elapsed_ms": round((time.perf_counter()-started)*1000, 2)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(request_once, range(20)))
    shared_client.close()
    assert all(item["status"] == 200 for item in results)
    times = sorted(item["elapsed_ms"] for item in results)
    evidence["concurrency"] = {"method": "20 authenticated series requests, 4 threads, shared HTTP connection pool after one warmup; elapsed excludes client initialization", "requests": results, "median_ms": statistics.median(times), "p95_ms": times[18]}
    with query_engine().connect() as conn:
        try:
            conn.execute(text("SELECT count(*) FROM users"))
        except DBAPIError as exc:
            assert exc.orig.sqlstate == "42501"
            evidence["checks"].append({"workflow": "database_role_rejects_user_table", "sqlstate": "42501"})
        else:
            raise AssertionError("Reader can access users")
    benchmark = measure_index()
    folder = ROOT / "docs" / "evidence"
    folder.mkdir(exist_ok=True)
    (folder / "system-verification.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    (folder / "query-benchmark.json").write_text(json.dumps(benchmark, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"acceptance": "passed", "dataset": evidence["dataset"], "concurrency_median_ms": statistics.median(times), "deepseek_tested": args.with_deepseek}, ensure_ascii=False))


if __name__ == "__main__":
    main()
