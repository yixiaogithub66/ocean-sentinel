"""Primary API workflows against transaction-isolated synthetic PostgreSQL fixtures."""
from datetime import date

import pytest
from sqlalchemy import delete, select

from app.models import (
    Alert,
    AuditLog,
    DataSource,
    IngestionWatermark,
    MonitoringPoint,
    Observation,
    SeaArea,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def synthetic_data(db_session):
    area = db_session.scalar(select(SeaArea).where(SeaArea.code == "east_china"))
    source = db_session.scalar(select(DataSource).where(DataSource.code == "noaa-oisst-v2.1-final"))
    point = MonitoringPoint(name="SYNTHETIC TEST GRID", code="SYNTHETIC_API_GRID", latitude=27.125, longitude=123.125, area_id=area.id)
    db_session.add(point)
    db_session.flush()
    for day, sst, anomaly in [(1, 18.0, 0.2), (2, 19.0, 2.4)]:
        db_session.add(Observation(point_id=point.id, source_id=source.id, observed_on=date(2001, 1, day), sst=sst, anomaly=anomaly, quality_flag="SYNTHETIC_TEST_FIXTURE"))
    db_session.commit()
    return point


def test_authentication_and_password_not_disclosed(client, users):
    assert client.get("/api/v1/areas").status_code == 401
    bad = client.post("/api/v1/auth/login", json={"username": users["admin"].username, "password": "wrong"})
    assert bad.status_code == 401
    response = client.post("/api/v1/auth/login", json={"username": users["admin"].username, "password": "Synthetic-test-password-42"})
    assert response.status_code == 200
    assert "password_hash" not in response.text
    token = response.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["role"] == "admin"


@pytest.mark.parametrize("path", ["/admin/users", "/admin/database", "/admin/audit"])
def test_viewer_cannot_read_admin_data(client, auth_headers, path):
    assert client.get("/api/v1" + path, headers=auth_headers["viewer"]).status_code == 403


def test_dashboard_filter_series_and_csv(client, auth_headers, synthetic_data):
    headers = auth_headers["viewer"]
    dashboard = client.get("/api/v1/dashboard", headers=headers).json()
    assert dashboard["latest_date"] == "2001-01-02"
    assert dashboard["observation_count"] == 2
    assert dashboard["mean_sst"] == 19.0
    assert dashboard["stale_days"] > 0
    points = client.get("/api/v1/points?search=SYNTHETIC_API_GRID&page_size=1", headers=headers).json()
    assert points["total"] == 1
    assert points["items"][0]["latest_sst"] == 19
    series = client.get(f"/api/v1/points/{synthetic_data.id}/series", headers=headers).json()
    assert len(series["items"]) == 2
    filtered = client.get(f"/api/v1/observations?point_id={synthetic_data.id}&start_date=2001-01-02", headers=headers).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["quality_flag"] == "SYNTHETIC_TEST_FIXTURE"
    exported = client.get(f"/api/v1/observations/export?point_id={synthetic_data.id}", headers=headers)
    assert exported.status_code == 200 and "text/csv" in exported.headers["content-type"]
    assert exported.headers["x-export-row-count"] == "2"
    assert "SYNTHETIC TEST GRID" in exported.text
    assert client.get("/api/v1/observations?page_size=10000", headers=headers).status_code == 422
    assert client.get("/api/v1/observations?start_date=2002-01-01&end_date=2001-01-01", headers=headers).status_code == 422


def test_csv_export_neutralizes_whitespace_prefixed_formula(
    client, auth_headers, db_session, synthetic_data
):
    synthetic_data.name = "  =2+2"
    db_session.commit()
    exported = client.get(
        f"/api/v1/observations/export?point_id={synthetic_data.id}",
        headers=auth_headers["viewer"],
    )
    assert exported.status_code == 200
    assert "'  =2+2" in exported.text


def test_empty_dashboard_is_honest(client, auth_headers):
    data = client.get("/api/v1/dashboard", headers=auth_headers["viewer"]).json()
    assert data["latest_date"] is None and data["mean_sst"] is None
    assert data["observation_count"] == 0 and data["points"] == [] and data["trend"] == []


def test_admin_user_lifecycle_and_audit(client, auth_headers, db_session):
    body = {"username": "new_synthetic_viewer", "password": "Synthetic-password-42", "display_name": "Synthetic viewer", "role": "viewer"}
    assert client.post("/api/v1/admin/users", headers=auth_headers["viewer"], json=body).status_code == 403
    created = client.post("/api/v1/admin/users", headers=auth_headers["admin"], json=body)
    assert created.status_code == 201
    user_id = created.json()["id"]
    assert "password" not in created.text
    assert client.post("/api/v1/admin/users", headers=auth_headers["admin"], json=body).status_code == 409
    result = client.patch(f"/api/v1/admin/users/{user_id}", headers=auth_headers["admin"], json={"role": "analyst", "password": "Synthetic-replacement-42"})
    assert result.status_code == 200 and result.json()["role"] == "analyst"
    logs = db_session.scalars(select(AuditLog).where(AuditLog.action == "user.update")).all()
    assert logs[-1].details == {"role": "analyst", "password_changed": True}


def test_last_active_admin_cannot_be_removed(client, auth_headers, users):
    response = client.patch(f"/api/v1/admin/users/{users['admin'].id}", headers=auth_headers["admin"], json={"is_active": False})
    assert response.status_code == 409


def test_rules_evaluate_and_idempotent_acknowledgement(client, auth_headers, synthetic_data, db_session):
    rule_body = {"name": "Synthetic test anomaly", "metric": "anomaly", "operator": ">=", "threshold": 2.1, "severity": "critical"}
    assert client.post("/api/v1/alert-rules", headers=auth_headers["analyst"], json=rule_body).status_code == 403
    rule = client.post("/api/v1/alert-rules", headers=auth_headers["admin"], json=rule_body)
    assert rule.status_code == 201
    evaluated = client.post("/api/v1/alerts/evaluate", headers=auth_headers["analyst"])
    assert evaluated.status_code == 200 and evaluated.json()["created"] >= 1
    assert client.post("/api/v1/alerts/evaluate", headers=auth_headers["analyst"]).json()["created"] == 0
    alert = db_session.scalar(select(Alert).where(Alert.point_id == synthetic_data.id, Alert.rule_id == rule.json()["id"]))
    assert client.post(f"/api/v1/alerts/{alert.id}/acknowledge", headers=auth_headers["viewer"]).status_code == 403
    first = client.post(f"/api/v1/alerts/{alert.id}/acknowledge", headers=auth_headers["analyst"])
    assert first.status_code == 200 and first.json()["status"] == "acknowledged"
    second = client.post(f"/api/v1/alerts/{alert.id}/acknowledge", headers=auth_headers["analyst"])
    assert second.json()["acknowledged_at"] == first.json()["acknowledged_at"]


def test_point_coordinates_are_not_patchable(client, auth_headers, synthetic_data):
    response = client.patch(f"/api/v1/points/{synthetic_data.id}", headers=auth_headers["admin"], json={"latitude": 30})
    assert response.status_code == 422


def test_import_and_forecast_invalid_requests(client, auth_headers, synthetic_data):
    assert client.post("/api/v1/data/import", headers=auth_headers["viewer"], json={"start_date": "2001-01-01", "end_date": "2001-01-02"}).status_code == 403
    assert client.post("/api/v1/data/import", headers=auth_headers["admin"], json={"start_date": "2002-01-01", "end_date": "2001-01-01"}).status_code == 422
    assert client.post("/api/v1/forecasts/run", headers=auth_headers["analyst"], json={"point_id": synthetic_data.id, "horizon": 4}).status_code == 422
    accepted = client.post("/api/v1/forecasts/run", headers=auth_headers["analyst"], json={"point_id": synthetic_data.id, "horizon": 3})
    assert accepted.status_code == 202
    assert accepted.json()["status"] == "pending"


def test_import_submission_creates_persisted_worker_job(client, auth_headers, db_session):
    from app.models import ImportRun, WorkerJob

    request = {"start_date": "2023-01-01", "end_date": "2025-12-31", "stride": 8}
    response = client.post("/api/v1/data/import", headers=auth_headers["admin"], json=request)
    assert response.status_code == 202
    body = response.json()
    job = db_session.get(WorkerJob, body["job_id"])
    run = db_session.get(ImportRun, body["id"])
    assert job is not None and job.status == "queued"
    assert run is not None and run.status == "pending" and run.job_id == job.id
    assert run.start_date.isoformat() == request["start_date"]
    assert run.end_date.isoformat() == request["end_date"]
    assert (run.end_date - run.start_date).days + 1 == 1096
    status_response = client.get(f"/api/v1/data/jobs/{job.id}", headers=auth_headers["viewer"])
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "queued"
    imports = client.get("/api/v1/data/imports", headers=auth_headers["viewer"]).json()
    row = next(item for item in imports["items"] if item["id"] == run.id)
    assert row["job_id"] == job.id and row["job_status"] == "queued"
    assert row["data_maturity"] == "final"
    repeated = client.post("/api/v1/data/import", headers=auth_headers["admin"], json=request)
    assert repeated.status_code == 202
    assert repeated.json()["id"] == run.id and repeated.json()["job_id"] == job.id


def test_forecast_submission_creates_pending_worker_job(client, auth_headers, db_session, synthetic_data):
    from app.models import ForecastRun, WorkerJob

    response = client.post(
        "/api/v1/forecasts/run",
        headers=auth_headers["analyst"],
        json={"point_id": synthetic_data.id, "horizon": 1},
    )
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "pending"
    job = db_session.get(WorkerJob, body["job_id"])
    run = db_session.get(ForecastRun, body["run_id"])
    assert job is not None and job.status == "queued"
    assert run is not None and run.status == "pending" and run.job_id == job.id
    runs = client.get(
        f"/api/v1/forecasts?point_id={synthetic_data.id}",
        headers=auth_headers["viewer"],
    ).json()["runs"]
    row = next(item for item in runs if item["id"] == run.id)
    assert row["job_id"] == job.id and row["job_status"] == "queued"


def test_incremental_status_and_sync_api_boundaries(client, auth_headers, db_session, synthetic_data):
    db_session.execute(delete(IngestionWatermark))
    db_session.commit()
    uninitialized = client.get(
        "/api/v1/data/incremental/status?through_date=2001-01-03",
        headers=auth_headers["viewer"],
    )
    assert uninitialized.status_code == 200
    assert uninitialized.json()["status"] == "uninitialized"
    assert uninitialized.json()["missing_dates"] == []

    from app.services.incremental import ensure_watermark

    source_id = db_session.scalar(
        select(DataSource.id).where(DataSource.code == "noaa-oisst-v2.1-final")
    )
    row = ensure_watermark(db_session, source_id)
    row.latest_complete_date = date(2001, 1, 2)
    db_session.commit()
    status_response = client.get(
        "/api/v1/data/incremental/status?through_date=2001-01-03",
        headers=auth_headers["viewer"],
    )
    assert status_response.status_code == 200
    assert status_response.json()["missing_dates"] == ["2001-01-03"]
    assert client.post(
        "/api/v1/data/incremental/sync",
        headers=auth_headers["viewer"],
        json={"through_date": "2001-01-03"},
    ).status_code == 403
    response = client.post(
        "/api/v1/data/incremental/sync",
        headers=auth_headers["admin"],
        json={"through_date": "2001-01-03"},
    )
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "pending"
    assert body["missing_dates"] == ["2001-01-03"]
    assert body["job_id"]
    assert body["run_id"]
    custom_scope = client.post(
        "/api/v1/data/incremental/sync",
        headers=auth_headers["admin"],
        json={
            "through_date": "2001-01-04",
            "bounds": {
                "west": 120.0,
                "east": 125.0,
                "south": 25.0,
                "north": 30.0,
            },
        },
    )
    assert custom_scope.status_code == 422
    assert "固定使用" in custom_scope.json()["detail"]


def test_watermarks_endpoint_and_refetch_rbac(client, auth_headers, db_session, synthetic_data):
    from app.services.incremental import ensure_watermark

    source_id = db_session.scalar(
        select(DataSource.id).where(DataSource.code == "noaa-oisst-v2.1-final")
    )
    row = ensure_watermark(db_session, source_id)
    row.latest_complete_date = date(2001, 1, 2)
    db_session.commit()
    watermarks = client.get(
        "/api/v1/data/watermarks", headers=auth_headers["viewer"]
    )
    assert watermarks.status_code == 200
    assert any(item["source_id"] == source_id for item in watermarks.json())
    assert client.post(
        "/api/v1/data/incremental/refetch",
        headers=auth_headers["viewer"],
        json={"target_date": "2001-01-02"},
    ).status_code == 403
    response = client.post(
        "/api/v1/data/incremental/refetch",
        headers=auth_headers["admin"],
        json={"target_date": "2001-01-02"},
    )
    assert response.status_code == 202
    assert response.json()["target_date"] == "2001-01-02"
    assert response.json()["job_id"]
    assert client.post(
        "/api/v1/data/incremental/refetch",
        headers=auth_headers["admin"],
        json={"target_date": "2099-01-01"},
    ).status_code == 422


def test_multiple_api_instances_run_without_singleton_lock(db_engine, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker

    import app.main as app_main

    monkeypatch.setattr(app_main, "SessionLocal", sessionmaker(bind=db_engine))
    with TestClient(app_main.app) as first:
        first_health = first.get("/api/v1/health").json()
        assert first_health["service"] == "ocean-sentinel"
        assert first_health["worker_jobs"] is True
        with TestClient(app_main.app) as second:
            second_health = second.get("/api/v1/health").json()
            assert second_health["service"] == "ocean-sentinel"
            assert second_health["worker_jobs"] is True
