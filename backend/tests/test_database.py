"""Integration fixtures below are synthetic, never genuine ocean observations."""
from datetime import date

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.models import DataSource, Forecast, ForecastRun, MonitoringPoint, Observation, SeaArea

pytestmark = pytest.mark.integration


@pytest.fixture
def synthetic_point(db_session):
    area = db_session.scalar(select(SeaArea).where(SeaArea.code == "east_china"))
    point = MonitoringPoint(name="Synthetic test grid", code="SYNTHETIC_TEST_CELL", latitude=27.125, longitude=122.125, area_id=area.id)
    db_session.add(point)
    db_session.flush()
    return point


def synthetic_observation(db_session, point, **overrides):
    source = db_session.scalar(select(DataSource).where(DataSource.code == "noaa-oisst-v2.1-final"))
    fields = {"point_id": point.id, "source_id": source.id, "observed_on": date(2001, 1, 1), "sst": 18.0, "anomaly": 0.3, "quality_flag": "SYNTHETIC_TEST_FIXTURE"}
    fields.update(overrides)
    return Observation(**fields)


def test_observation_unique_and_transaction_rollback(db_session, synthetic_point):
    db_session.add(synthetic_observation(db_session, synthetic_point))
    db_session.commit()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(synthetic_observation(db_session, synthetic_point))
            db_session.flush()
    assert db_session.scalar(select(func.count()).select_from(Observation).where(Observation.point_id == synthetic_point.id)) == 1


@pytest.mark.parametrize("sst", [-6, 46, float("nan"), float("inf")])
def test_database_rejects_implausible_observations(db_session, synthetic_point, sst):
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(synthetic_observation(db_session, synthetic_point, sst=sst))
            db_session.flush()


def test_database_rejects_orphan_observation(db_session, synthetic_point):
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(synthetic_observation(db_session, synthetic_point, point_id=2_000_000_000))
            db_session.flush()


def test_historical_point_coordinate_trigger(db_session, synthetic_point):
    db_session.add(synthetic_observation(db_session, synthetic_point))
    db_session.commit()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(text("UPDATE monitoring_points SET latitude=29 WHERE id=:id"), {"id": synthetic_point.id})


def test_forecast_target_date_trigger(db_session, synthetic_point):
    run = ForecastRun(point_id=synthetic_point.id, status="completed", model_name="synthetic_test", trained_until=date(2001, 1, 1), horizon=3)
    db_session.add(run)
    db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(Forecast(run_id=run.id, point_id=synthetic_point.id, target_date=date(2001, 1, 3), horizon=1, predicted_sst=18, lower_bound=17, upper_bound=19))
            db_session.flush()


def test_safe_views_exclude_user_and_secret_fields(db_session):
    columns = db_session.execute(text("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema='public' AND table_name LIKE 'v_%'"))
    names = {row.column_name for row in columns}
    assert not names & {"password_hash", "username", "user_id", "deepseek_api_key", "parameters"}
    assert {"sst", "anomaly", "predicted_sst", "observed_on"} <= names
