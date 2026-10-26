"""Primary API workflows against transaction-isolated synthetic PostgreSQL fixtures."""
from datetime import date

import pytest
from sqlalchemy import select

from app.models import Alert, AuditLog, DataSource, MonitoringPoint, Observation, SeaArea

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
    assert client.post("/api/v1/forecasts/run", headers=auth_headers["analyst"], json={"point_id": synthetic_data.id, "horizon": 3}).status_code == 422


def test_import_run_is_persisted_before_background_dispatch(client, auth_headers, db_session, monkeypatch):
    from app.api import data
    from app.models import ImportRun

    scheduled = []
    monkeypatch.setattr(data, "execute_import", lambda run_id, body: scheduled.append(run_id))
    request = {"start_date": "2001-01-01", "end_date": "2001-01-02", "stride": 8}
    response = client.post("/api/v1/data/import", headers=auth_headers["admin"], json=request)
    assert response.status_code == 202
    run_id = response.json()["id"]
    assert scheduled == [run_id]
    assert db_session.get(ImportRun, run_id).status == "pending"
    assert client.post("/api/v1/data/import", headers=auth_headers["admin"], json=request).status_code == 409


def test_startup_marks_interrupted_imports_and_forecasts_failed(db_session, synthetic_data):
    from app.api.data import recover_interrupted_jobs
    from app.models import ForecastRun, ImportRun

    run = ImportRun(start_date=date(2001, 1, 1), end_date=date(2001, 1, 2), status="running")
    forecast = ForecastRun(point_id=synthetic_data.id, status="running")
    db_session.add_all([run, forecast])
    db_session.commit()
    assert recover_interrupted_jobs(db_session) == {"imports": 1, "forecasts": 1}
    db_session.refresh(run)
    assert run.status == "failed" and run.finished_at is not None
    assert "幂等" in run.error_message
    db_session.refresh(forecast)
    assert forecast.status == "failed" and forecast.finished_at is not None


def test_lifespan_rejects_second_api_worker(db_engine, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker

    import app.main as app_main

    monkeypatch.setattr(app_main, "engine", db_engine)
    monkeypatch.setattr(app_main, "SessionLocal", sessionmaker(bind=db_engine))
    with TestClient(app_main.app) as first:
        assert first.get("/api/v1/health").json()["service"] == "ocean-sentinel"
        with pytest.raises(RuntimeError, match="单实例单worker"):
            with TestClient(app_main.app):
                pass
