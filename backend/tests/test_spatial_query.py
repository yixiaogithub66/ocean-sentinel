"""Haversine precision, bounded radius API filters and permission boundaries."""

from __future__ import annotations

import math
from datetime import date

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import DataSource, MonitoringPoint, Observation, SeaArea

pytestmark = pytest.mark.integration


def make_geo_points(db_session: Session) -> list[MonitoringPoint]:
    area = db_session.scalar(select(SeaArea).limit(1))
    source = db_session.scalar(
        select(DataSource).where(DataSource.code == "noaa-oisst-v2.1-final")
    )
    assert area is not None and source is not None
    points = [
        MonitoringPoint(
            area_id=area.id,
            name="SYNTHETIC GEO CENTER",
            code="SYNTHETIC_GEO_CENTER",
            latitude=20.0,
            longitude=120.0,
            kind="analysis_cell",
        ),
        MonitoringPoint(
            area_id=area.id,
            name="SYNTHETIC GEO NEAR",
            code="SYNTHETIC_GEO_NEAR",
            latitude=21.0,
            longitude=120.0,
            kind="analysis_cell",
        ),
        MonitoringPoint(
            area_id=area.id,
            name="SYNTHETIC GEO FAR",
            code="SYNTHETIC_GEO_FAR",
            latitude=25.0,
            longitude=120.0,
            kind="analysis_cell",
        ),
    ]
    db_session.add_all(points)
    db_session.flush()
    for index, point in enumerate(points):
        db_session.add(
            Observation(
                point_id=point.id,
                source_id=source.id,
                observed_on=date(2024, 1, 1),
                sst=20.0 + index,
                quality_flag="SYNTHETIC_GEO_FIXTURE",
            )
        )
    db_session.commit()
    return points


def test_haversine_is_immutable_strict_and_within_precision_bound(
    db_session: Session,
) -> None:
    distance = db_session.scalar(
        text(
            "SELECT ocean_haversine_km("
            "0::double precision, 0::double precision, "
            "0::double precision, 1::double precision)"
        )
    )
    properties = db_session.execute(
        text(
            """
            SELECT provolatile, proisstrict, proparallel
            FROM pg_proc
            WHERE oid = 'public.ocean_haversine_km(double precision,double precision,double precision,double precision)'::regprocedure
            """
        )
    ).one()

    independent = (
        2
        * 6371.0088
        * math.asin(
            math.sqrt(
                math.sin(0) ** 2
                + math.cos(0)
                * math.cos(0)
                * math.sin(math.radians(1) / 2) ** 2
            )
        )
    )
    assert abs(float(distance) - independent) / independent <= 0.000005
    assert tuple(properties) == ("i", True, "s")


def test_radius_filters_overview_points_observations_and_export(
    client,
    auth_headers,
    db_session: Session,
) -> None:
    points = make_geo_points(db_session)
    query = "center_lat=20&center_lon=120&radius_km=150"
    headers = auth_headers["viewer"]

    nearby = client.get(f"/api/v1/points?{query}", headers=headers)
    assert nearby.status_code == 200
    assert {row["id"] for row in nearby.json()["items"]} == {
        points[0].id,
        points[1].id,
    }
    observations = client.get(f"/api/v1/observations?{query}", headers=headers)
    assert observations.status_code == 200
    assert observations.json()["total"] == 2
    dashboard = client.get(f"/api/v1/dashboard?{query}", headers=headers)
    assert dashboard.status_code == 200
    assert dashboard.json()["point_count"] == 2
    assert dashboard.json()["spatial_filter"]["radius_km"] == 150
    exported = client.get(
        f"/api/v1/observations/export?{query}",
        headers=headers,
    )
    assert exported.status_code == 200
    assert exported.headers["x-export-row-count"] == "2"
    assert "SYNTHETIC GEO FAR" not in exported.text


def test_partial_or_invalid_radius_parameters_fail_closed(
    client,
    auth_headers,
) -> None:
    headers = auth_headers["viewer"]
    assert (
        client.get(
            "/api/v1/points?center_lat=20&center_lon=120",
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/api/v1/observations?center_lat=20&center_lon=120&radius_km=0",
            headers=headers,
        ).status_code
        == 422
    )
