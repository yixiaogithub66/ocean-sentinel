"""Database adapters for strict climatology import and MHW event evaluation."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    ClimatologyBaseline,
    ClimatologyDailyStat,
    DataSource,
    MarineHeatwaveEvent,
    MonitoringPoint,
    Observation,
)
from app.services.climatology import validate_climatology_csv
from app.services.marine_heatwaves import (
    DailyClimatology,
    DetectionStatus,
    detect_marine_heatwaves,
)
from app.services.ocean_data import SOURCE_CODE

METHOD = "Hobday event: SST > daily p90; >=5 exceedance days; <=2-day bridge"
INSERT_BATCH_SIZE = 5000


def _active_analysis_point_ids(session: Session) -> set[int]:
    return set(
        session.scalars(
            select(MonitoringPoint.id).where(
                MonitoringPoint.kind == "analysis_cell",
                MonitoringPoint.is_active.is_(True),
            )
        ).all()
    )


def import_climatology(
    session: Session,
    payload: bytes,
    *,
    name: str,
    source_url: str,
    imported_by: int | None,
    expected_point_ids: set[int] | None = None,
    expected_days: int = 366,
    expected_sha256: str | None = None,
) -> ClimatologyBaseline:
    """Validate the complete file and retain no partial baseline on failure."""
    point_ids = (
        _active_analysis_point_ids(session)
        if expected_point_ids is None
        else expected_point_ids
    )
    validation = validate_climatology_csv(
        payload,
        expected_point_ids=point_ids,
        expected_days=expected_days,
        expected_sha256=expected_sha256,
    )
    existing = session.scalar(
        select(ClimatologyBaseline.id).where(
            ClimatologyBaseline.sha256 == validation["sha256"]
        )
    )
    if existing is not None:
        raise ValueError("该气候态文件 SHA-256 已导入")
    source = session.scalar(
        select(DataSource).where(DataSource.code == SOURCE_CODE)
    )
    if source is None:
        raise ValueError("NOAA OISST 数据来源不存在")
    baseline = ClimatologyBaseline(
        source_id=source.id,
        name=name.strip(),
        source_url=source_url.strip(),
        sha256=validation["sha256"],
        baseline_years=validation["min_baseline_years"],
        point_count=validation["point_count"],
        day_count=validation["days_per_point"],
        row_count=validation["rows"],
        is_standard_30y=validation["is_standard_30y"],
        imported_by=imported_by,
    )
    session.add(baseline)
    session.flush()

    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
    batch: list[dict[str, Any]] = []
    for raw in reader:
        batch.append(
            {
                "baseline_id": baseline.id,
                "point_id": int(raw["point_id"]),
                "day_of_year": int(raw["day_of_year"]),
                "mean_sst": float(raw["mean_sst"]),
                "p90_sst": float(raw["p90_sst"]),
                "baseline_years": int(raw["baseline_years"]),
            }
        )
        if len(batch) >= INSERT_BATCH_SIZE:
            session.bulk_insert_mappings(ClimatologyDailyStat, batch)
            batch.clear()
    if batch:
        session.bulk_insert_mappings(ClimatologyDailyStat, batch)
    session.flush()
    return baseline


def baseline_payload(baseline: ClimatologyBaseline | None) -> dict[str, Any] | None:
    if baseline is None:
        return None
    return {
        "id": baseline.id,
        "name": baseline.name,
        "source_url": baseline.source_url,
        "sha256": baseline.sha256,
        "baseline_years": baseline.baseline_years,
        "point_count": baseline.point_count,
        "day_count": baseline.day_count,
        "row_count": baseline.row_count,
        "is_standard_30y": baseline.is_standard_30y,
        "imported_at": baseline.imported_at,
    }


def latest_climatology_baseline(session: Session) -> ClimatologyBaseline | None:
    return session.scalar(
        select(ClimatologyBaseline)
        .order_by(
            ClimatologyBaseline.imported_at.desc(),
            ClimatologyBaseline.id.desc(),
        )
        .limit(1)
    )


def baseline_status(
    session: Session,
    baseline: ClimatologyBaseline | None,
) -> dict[str, Any]:
    if baseline is None:
        return {
            "climatology_status": "baseline_unavailable",
            "detection_ready": False,
            "baseline": None,
            "method": METHOD,
            "reason": "未导入逐日气候态，禁止生成海洋热浪事件",
            "last_evaluated_at": None,
            "last_events_created": None,
        }
    last_evaluation = session.scalar(
        select(AuditLog)
        .where(
            AuditLog.action == "mhw.evaluate",
            AuditLog.entity_type == "climatology_baseline",
            AuditLog.entity_id == str(baseline.id),
        )
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(1)
    )
    if not baseline.is_standard_30y:
        return {
            "climatology_status": "short_sample_degraded",
            "detection_ready": False,
            "baseline": baseline_payload(baseline),
            "method": METHOD,
            "reason": "所选气候态基线不足30年，禁止生成海洋热浪事件",
            "last_evaluated_at": (
                last_evaluation.created_at if last_evaluation is not None else None
            ),
            "last_events_created": (
                (last_evaluation.details or {}).get("events_created")
                if last_evaluation is not None
                else None
            ),
        }
    return {
        "climatology_status": "standard_30y",
        "detection_ready": True,
        "baseline": baseline_payload(baseline),
        "method": METHOD,
        "reason": None,
        "last_evaluated_at": (
            last_evaluation.created_at if last_evaluation is not None else None
        ),
        "last_events_created": (
            (last_evaluation.details or {}).get("events_created")
            if last_evaluation is not None
            else None
        ),
    }


def climatology_status(session: Session) -> dict[str, Any]:
    return baseline_status(session, latest_climatology_baseline(session))


def _contiguous_segments(
    days: Sequence[date],
    values: Sequence[float],
) -> Iterable[tuple[list[date], list[float]]]:
    if not days:
        return
    start = 0
    for index in range(1, len(days) + 1):
        if index == len(days) or days[index] - days[index - 1] != timedelta(days=1):
            yield list(days[start:index]), list(values[start:index])
            start = index


def _evaluate_point(
    session: Session,
    *,
    baseline: ClimatologyBaseline,
    point_id: int,
) -> tuple[list[MarineHeatwaveEvent], int, int]:
    rows = session.execute(
        select(Observation.observed_on, Observation.sst)
        .join(DataSource, Observation.source_id == DataSource.id)
        .where(
            Observation.point_id == point_id,
            DataSource.code == SOURCE_CODE,
        )
        .order_by(Observation.observed_on)
    ).all()
    if not rows:
        return [], 0, 0
    climate_rows = session.execute(
        select(
            ClimatologyDailyStat.day_of_year,
            ClimatologyDailyStat.mean_sst,
            ClimatologyDailyStat.p90_sst,
        ).where(
            ClimatologyDailyStat.baseline_id == baseline.id,
            ClimatologyDailyStat.point_id == point_id,
        )
    ).all()
    climatology = {
        int(day): DailyClimatology(float(mean), float(p90))
        for day, mean, p90 in climate_rows
    }
    days = [row.observed_on for row in rows]
    values = [float(row.sst) for row in rows]
    observations = dict(zip(days, values, strict=True))
    events: list[MarineHeatwaveEvent] = []
    complete_segments = 0
    degraded_segments = 0
    segments = list(_contiguous_segments(days, values))
    if len(segments) > 1:
        # A standard event cannot be silently truncated at an observation gap.
        return [], 0, 1
    for segment_days, segment_values in segments:
        result = detect_marine_heatwaves(
            list(zip(segment_days, segment_values, strict=True)),
            climatology,
        )
        if result.status is not DetectionStatus.COMPLETE:
            degraded_segments += 1
            continue
        complete_segments += 1
        for detected in result.events:
            exceedance_days = sum(
                observations[day] > climatology[day.timetuple().tm_yday].p90_sst
                for day in detected.event_days
            )
            events.append(
                MarineHeatwaveEvent(
                    baseline_id=baseline.id,
                    point_id=point_id,
                    start_date=detected.start_date,
                    end_date=detected.end_date,
                    duration_days=detected.duration_days,
                    exceedance_days=exceedance_days,
                    mean_intensity=detected.mean_intensity,
                    max_intensity=detected.max_intensity,
                    cumulative_intensity=detected.cumulative_intensity,
                    peak_date=detected.peak_date,
                )
            )
    return events, complete_segments, degraded_segments


def evaluate_marine_heatwaves(
    session: Session,
    *,
    baseline_id: int | None = None,
) -> dict[str, Any]:
    baseline = (
        session.get(ClimatologyBaseline, baseline_id)
        if baseline_id is not None
        else latest_climatology_baseline(session)
    )
    if baseline is None:
        return {
            **climatology_status(session),
            "evaluated_points": 0,
            "events_created": 0,
        }
    if not baseline.is_standard_30y:
        return {
            **baseline_status(session, baseline),
            "evaluated_points": 0,
            "events_created": 0,
        }

    point_ids = _active_analysis_point_ids(session)
    session.execute(
        delete(MarineHeatwaveEvent).where(
            MarineHeatwaveEvent.baseline_id == baseline.id
        )
    )
    events_created = 0
    degraded_points = 0
    no_observation_points = 0
    for point_id in sorted(point_ids):
        events, complete_segments, degraded_segments = _evaluate_point(
            session,
            baseline=baseline,
            point_id=point_id,
        )
        if not complete_segments and not degraded_segments:
            no_observation_points += 1
            continue
        if degraded_segments:
            degraded_points += 1
        for event in events:
            session.add(event)
            events_created += 1
    session.flush()
    coverage_start, data_cutoff, observation_count = session.execute(
        select(
            func.min(Observation.observed_on),
            func.max(Observation.observed_on),
            func.count(),
        )
        .join(DataSource, Observation.source_id == DataSource.id)
        .where(
            Observation.point_id.in_(point_ids),
            DataSource.code == SOURCE_CODE,
        )
    ).one()
    return {
        "climatology_status": "standard_30y",
        "detection_ready": True,
        "baseline": baseline_payload(baseline),
        "method": METHOD,
        "evaluated_points": len(point_ids) - no_observation_points,
        "no_observation_points": no_observation_points,
        "degraded_points": degraded_points,
        "events_created": events_created,
        "coverage_start": coverage_start,
        "coverage_end": data_cutoff,
        "observation_count": observation_count,
        "data_cutoff": data_cutoff,
        "stale_days": (date.today() - data_cutoff).days if data_cutoff else None,
    }
