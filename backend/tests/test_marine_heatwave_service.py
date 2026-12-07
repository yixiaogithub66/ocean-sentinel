"""PostgreSQL integration for climatology import, MHW events and API isolation."""

from __future__ import annotations

import hashlib
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import (
    ClimatologyBaseline,
    ClimatologyDailyStat,
    DataSource,
    MarineHeatwaveEvent,
    MonitoringPoint,
    Observation,
    SeaArea,
)
from app.services.marine_heatwave_service import (
    climatology_status,
    evaluate_marine_heatwaves,
    import_climatology,
)

pytestmark = pytest.mark.integration


def make_point(
    db_session: Session,
    *,
    suffix: str,
    observations: list[tuple[date, float]] | None = None,
) -> MonitoringPoint:
    area = db_session.scalar(select(SeaArea).limit(1))
    source = db_session.scalar(
        select(DataSource).where(DataSource.code == "noaa-oisst-v2.1-final")
    )
    assert area is not None and source is not None
    latitude_offset = sum(map(ord, suffix)) % 40
    longitude_offset = sum(map(ord, suffix[::-1])) % 40
    point = MonitoringPoint(
        area_id=area.id,
        name=f"SYNTHETIC MHW GRID {suffix}",
        code=f"SYNTHETIC_MHW_{suffix}",
        latitude=10.125 + latitude_offset * 0.25,
        longitude=110.125 + longitude_offset * 0.25,
        kind="analysis_cell",
        is_active=True,
    )
    db_session.add(point)
    db_session.flush()
    for day, sst in observations or []:
        db_session.add(
            Observation(
                point_id=point.id,
                source_id=source.id,
                observed_on=day,
                sst=sst,
                quality_flag="SYNTHETIC_MHW_FIXTURE",
            )
        )
    db_session.commit()
    return point


def climatology_csv(
    point_ids: list[int],
    *,
    days: int,
    baseline_years: int = 30,
    mean_sst: float = 20.0,
    p90_sst: float = 21.0,
) -> bytes:
    lines = ["point_id,day_of_year,mean_sst,p90_sst,baseline_years"]
    for point_id in point_ids:
        for day_of_year in range(1, days + 1):
            lines.append(
                f"{point_id},{day_of_year},{mean_sst},{p90_sst},{baseline_years}"
            )
    return ("\n".join(lines) + "\n").encode()


def test_standard_climatology_import_and_hobday_event_are_idempotent(
    db_session: Session,
) -> None:
    start = date(2024, 1, 1)
    hot_days = [(start + timedelta(days=index), 22.0 + index) for index in range(5)]
    cool_days = [(start + timedelta(days=index), 20.5) for index in range(5)]
    hot = make_point(db_session, suffix="HOT", observations=hot_days)
    cool = make_point(db_session, suffix="COOL", observations=cool_days)
    payload = climatology_csv([hot.id, cool.id], days=5)

    baseline = import_climatology(
        db_session,
        payload,
        name="SYNTHETIC 30Y BASELINE",
        source_url="https://example.invalid/synthetic-climatology.csv",
        imported_by=None,
        expected_point_ids={hot.id, cool.id},
        expected_days=5,
    )
    db_session.commit()

    assert baseline.is_standard_30y is True
    assert baseline.row_count == 10
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(ClimatologyDailyStat)
            .where(ClimatologyDailyStat.baseline_id == baseline.id)
        )
        == 10
    )
    assert climatology_status(db_session)["climatology_status"] == "standard_30y"

    first = evaluate_marine_heatwaves(db_session, baseline_id=baseline.id)
    db_session.commit()
    second = evaluate_marine_heatwaves(db_session, baseline_id=baseline.id)
    db_session.commit()

    assert first["events_created"] == 1
    assert second["events_created"] == 1
    assert (
        db_session.scalar(select(func.count()).select_from(MarineHeatwaveEvent))
        == 1
    )
    event = db_session.scalars(select(MarineHeatwaveEvent)).one()
    assert event.point_id == hot.id
    assert event.start_date == start
    assert event.end_date == start + timedelta(days=4)
    assert event.duration_days == 5
    assert event.exceedance_days == 5
    assert event.mean_intensity == pytest.approx(4.0)
    view_row = db_session.execute(
        text(
            "SELECT point_name, climatology_status, dataset_kind "
            "FROM v_mhw_events WHERE event_id=:event_id"
        ),
        {"event_id": event.id},
    ).mappings().one()
    assert view_row["point_name"] == hot.name
    assert view_row["climatology_status"] == "standard_30y"
    assert "not physical stations" in view_row["dataset_kind"]


def test_short_baseline_degrades_and_never_labels_events(
    db_session: Session,
) -> None:
    start = date(2024, 1, 1)
    point = make_point(
        db_session,
        suffix="SHORT",
        observations=[
            (start + timedelta(days=index), 30.0) for index in range(5)
        ],
    )
    payload = climatology_csv(
        [point.id],
        days=5,
        baseline_years=20,
    )
    baseline = import_climatology(
        db_session,
        payload,
        name="SYNTHETIC SHORT BASELINE",
        source_url="https://example.invalid/short-climatology.csv",
        imported_by=None,
        expected_point_ids={point.id},
        expected_days=5,
    )
    db_session.commit()

    status = climatology_status(db_session)
    result = evaluate_marine_heatwaves(db_session, baseline_id=baseline.id)
    db_session.commit()

    assert baseline.is_standard_30y is False
    assert status["climatology_status"] == "short_sample_degraded"
    assert status["detection_ready"] is False
    assert result["events_created"] == 0
    assert db_session.scalar(select(func.count()).select_from(MarineHeatwaveEvent)) == 0


def test_climatology_upload_api_rbac_and_duplicate_sha(
    client,
    auth_headers,
    db_session: Session,
) -> None:
    point = make_point(db_session, suffix="UPLOAD")
    payload = climatology_csv([point.id], days=366)
    sha256 = hashlib.sha256(payload).hexdigest()
    form = {
        "name": "SYNTHETIC UPLOAD BASELINE",
        "source_url": "https://example.invalid/upload-climatology.csv",
        "expected_sha256": sha256,
    }

    viewer = client.post(
        "/api/v1/data/climatology/import",
        headers=auth_headers["viewer"],
        data=form,
        files={"file": ("climatology.csv", payload, "text/csv")},
    )
    assert viewer.status_code == 403
    accepted = client.post(
        "/api/v1/data/climatology/import",
        headers=auth_headers["admin"],
        data=form,
        files={"file": ("climatology.csv", payload, "text/csv")},
    )
    assert accepted.status_code == 201
    assert accepted.json()["row_count"] == 366
    duplicate = client.post(
        "/api/v1/data/climatology/import",
        headers=auth_headers["admin"],
        data=form,
        files={"file": ("climatology.csv", payload, "text/csv")},
    )
    assert duplicate.status_code == 409
    assert (
        db_session.scalar(select(func.count()).select_from(ClimatologyBaseline))
        == 1
    )


def test_mhw_api_keeps_static_alerts_separate_and_blocks_viewer_evaluation(
    client,
    auth_headers,
    db_session: Session,
) -> None:
    start = date(2024, 1, 1)
    point = make_point(
        db_session,
        suffix="API",
        observations=[
            (start + timedelta(days=index), 23.0) for index in range(5)
        ],
    )
    payload = climatology_csv([point.id], days=5)
    baseline = import_climatology(
        db_session,
        payload,
        name="SYNTHETIC API BASELINE",
        source_url="https://example.invalid/api-climatology.csv",
        imported_by=None,
        expected_point_ids={point.id},
        expected_days=5,
    )
    db_session.commit()

    before = client.get(
        "/api/v1/alerts/mhw/status",
        headers=auth_headers["viewer"],
    )
    assert before.status_code == 200
    assert before.json()["last_evaluated_at"] is None
    denied = client.post(
        "/api/v1/alerts/mhw/evaluate",
        headers=auth_headers["viewer"],
        json={"baseline_id": baseline.id},
    )
    assert denied.status_code == 403
    evaluated = client.post(
        "/api/v1/alerts/mhw/evaluate",
        headers=auth_headers["analyst"],
        json={"baseline_id": baseline.id},
    )
    assert evaluated.status_code == 200
    assert evaluated.json()["events_created"] == 1
    assert evaluated.json()["coverage_start"] == start.isoformat()
    assert evaluated.json()["coverage_end"] == (start + timedelta(days=4)).isoformat()
    assert evaluated.json()["observation_count"] == 5
    assert evaluated.json()["stale_days"] == (date.today() - (start + timedelta(days=4))).days
    status = client.get(
        "/api/v1/alerts/mhw/status",
        headers=auth_headers["viewer"],
    )
    assert status.status_code == 200
    assert status.json()["climatology_status"] == "standard_30y"
    assert status.json()["last_evaluated_at"] is not None
    assert status.json()["last_events_created"] == 1
    assert status.json()["coverage_start"] == start.isoformat()
    assert status.json()["coverage_end"] == (start + timedelta(days=4)).isoformat()
    assert status.json()["observation_count"] == 5
    assert status.json()["data_cutoff"] == (start + timedelta(days=4)).isoformat()
    events = client.get(
        "/api/v1/alerts/mhw",
        headers=auth_headers["viewer"],
    )
    assert events.status_code == 200
    assert events.json()["total"] == 1
    assert events.json()["items"][0]["point_id"] == point.id
    assert events.json()["items"][0]["climatology_status"] == "standard_30y"

    threshold_events = client.get(
        "/api/v1/alerts",
        headers=auth_headers["viewer"],
    )
    assert threshold_events.status_code == 200
    assert threshold_events.json()["total"] == 0


def test_no_observation_point_is_counted_separately_from_degraded(
    db_session: Session,
) -> None:
    start = date(2024, 1, 1)
    observed = make_point(
        db_session,
        suffix="OBSERVED",
        observations=[(start + timedelta(days=i), 22.0) for i in range(5)],
    )
    empty = make_point(db_session, suffix="EMPTY", observations=[])
    baseline = import_climatology(
        db_session,
        climatology_csv([observed.id, empty.id], days=5),
        name="SYNTHETIC 30Y BASELINE",
        source_url="https://example.invalid/synthetic-climatology.csv",
        imported_by=None,
        expected_point_ids={observed.id, empty.id},
        expected_days=5,
    )
    db_session.commit()
    result = evaluate_marine_heatwaves(db_session, baseline_id=baseline.id)
    assert result["evaluated_points"] == 1
    assert result["no_observation_points"] == 1
    assert result["degraded_points"] == 0


def test_observation_gap_degrades_point_instead_of_truncating_event(
    db_session: Session,
) -> None:
    start = date(2024, 1, 1)
    gapped = make_point(
        db_session,
        suffix="GAPPED",
        observations=[
            (start + timedelta(days=i), 22.0)
            for i in (0, 1, 2, 4, 5, 6)
        ],
    )
    baseline = import_climatology(
        db_session,
        climatology_csv([gapped.id], days=7),
        name="SYNTHETIC 30Y BASELINE",
        source_url="https://example.invalid/synthetic-climatology.csv",
        imported_by=None,
        expected_point_ids={gapped.id},
        expected_days=7,
    )
    db_session.commit()
    result = evaluate_marine_heatwaves(db_session, baseline_id=baseline.id)
    assert result["degraded_points"] == 1
    assert result["events_created"] == 0
