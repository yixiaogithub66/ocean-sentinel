"""Watermark-driven NOAA intake with completeness gates and final revisions."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    DataSource,
    ImportRun,
    IngestionWatermark,
    MonitoringPoint,
    Observation,
)
from app.services import ocean_data
from app.services.job_manager import LeaseLostError

SOURCE_CODE = ocean_data.SOURCE_CODE
DEFAULT_BOUNDS = ocean_data.DEFAULT_BOUNDS
MAX_SYNC_DAYS = 366


def utc_yesterday() -> date:
    return datetime.now(UTC).date() - timedelta(days=1)


def source(session: Session) -> DataSource:
    row = session.scalar(select(DataSource).where(DataSource.code == SOURCE_CODE))
    if row is None:
        raise ValueError("NOAA OISST 来源尚未登记，请先完成基准导入")
    return row


def active_point_count(session: Session) -> int:
    return (
        session.scalar(
            select(func.count())
            .select_from(MonitoringPoint)
            .where(
                MonitoringPoint.kind == "analysis_cell",
                MonitoringPoint.is_active.is_(True),
            )
        )
        or 0
    )


def watermark(session: Session, source_id: int) -> IngestionWatermark | None:
    return session.scalar(
        select(IngestionWatermark).where(IngestionWatermark.source_id == source_id)
    )


def ensure_watermark(session: Session, source_id: int) -> IngestionWatermark:
    row = watermark(session, source_id)
    if row is None:
        row = IngestionWatermark(source_id=source_id)
        session.add(row)
        session.flush()
    return row


def _date_range(start: date, end: date) -> list[date]:
    if start > end:
        return []
    return [
        start + timedelta(days=offset)
        for offset in range((end - start).days + 1)
    ]


def incomplete_dates(
    session: Session,
    *,
    source_id: int,
    start: date,
    end: date,
    expected_points: int | None = None,
) -> list[date]:
    dates = _date_range(start, end)
    if not dates:
        return []
    expected = expected_points if expected_points is not None else active_point_count(session)
    if expected <= 0:
        return dates
    rows = session.execute(
        select(Observation.observed_on, func.count(func.distinct(Observation.point_id)))
        .join(MonitoringPoint, Observation.point_id == MonitoringPoint.id)
        .where(
            Observation.source_id == source_id,
            Observation.observed_on >= start,
            Observation.observed_on <= end,
            MonitoringPoint.kind == "analysis_cell",
            MonitoringPoint.is_active.is_(True),
        )
        .group_by(Observation.observed_on)
    ).all()
    counts = {row[0]: row[1] for row in rows}
    return [day for day in dates if counts.get(day, 0) < expected]


def display_watermark(row: IngestionWatermark | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": row.id,
        "source_id": row.source_id,
        "latest_complete_date": row.latest_complete_date,
        "last_attempted_date": row.last_attempted_date,
        "last_success_at": row.last_success_at,
        "last_error": row.last_error,
        "revision_count": row.revision_count,
        "updated_at": row.updated_at,
    }


def status(session: Session, through_date: date | None = None) -> dict[str, Any]:
    source_row = source(session)
    row = watermark(session, source_row.id)
    expected = active_point_count(session)
    latest_observation = session.scalar(select(func.max(Observation.observed_on)))
    target = min(through_date or utc_yesterday(), utc_yesterday())
    latest = row.latest_complete_date if row else None
    missing: list[date] = []
    if latest is not None and expected > 0 and latest < target:
        missing = incomplete_dates(
            session,
            source_id=source_row.id,
            start=latest + timedelta(days=1),
            end=target,
            expected_points=expected,
        )
    initialized = latest is not None and expected > 0
    return {
        "source_id": source_row.id,
        "source_code": source_row.code,
        "source_name": source_row.name,
        "initialized": initialized,
        "expected_points": expected,
        "latest_observation_date": latest_observation,
        "target_through": target,
        "watermark": display_watermark(row),
        "missing_dates": missing,
        "missing_count": len(missing),
        "status": (
            "uninitialized"
            if not initialized
            else "up_to_date"
            if not missing
            else "update_available"
        ),
    }


def missing_dates_for_sync(
    session: Session,
    *,
    through_date: date | None,
    expected_points: int | None = None,
) -> tuple[DataSource, IngestionWatermark | None, date, int, list[date]]:
    source_row = source(session)
    row = watermark(session, source_row.id)
    expected = expected_points if expected_points is not None else active_point_count(session)
    target = min(through_date or utc_yesterday(), utc_yesterday())
    if row is None or row.latest_complete_date is None:
        raise ValueError("水位尚未初始化，请先完成基准导入")
    if expected <= 0:
        raise ValueError("活动分析网格为空，无法计算单日完整性")
    if row.latest_complete_date >= target:
        return source_row, row, target, expected, []
    missing = incomplete_dates(
        session,
        source_id=source_row.id,
        start=row.latest_complete_date + timedelta(days=1),
        end=target,
        expected_points=expected,
    )
    if len(missing) > MAX_SYNC_DAYS:
        raise ValueError(
            f"单次增量计划最多 {MAX_SYNC_DAYS} 天，请缩小截止日"
        )
    return source_row, row, target, expected, missing


def sync_incremental(
    session: Session,
    *,
    run_id: int,
    target_dates: list[date],
    bounds: Mapping[str, float],
    stride: int,
    advance_watermark: bool = True,
    lease_check: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Fetch and complete each day; the watermark advances only after both."""
    run = session.get(ImportRun, run_id)
    if run is None:
        raise ValueError("增量任务缺少导入运行记录")
    dates = sorted(set(target_dates))
    if not dates:
        raise ValueError("增量任务没有待处理日期")
    today = utc_yesterday()
    if any(day > today for day in dates):
        raise ValueError("增量日期必须不晚于 UTC 昨日")
    source_row = source(session)
    wm = ensure_watermark(session, source_row.id)
    if advance_watermark and wm.latest_complete_date is None:
        raise ValueError("水位尚未初始化，不能执行会推进水位的增量任务")
    complete_days: set[date] = set()
    if advance_watermark and wm.latest_complete_date is not None:
        scan_start = wm.latest_complete_date + timedelta(days=1)
        scan_end = max(dates)
        scan_days = set(_date_range(scan_start, scan_end))
        if scan_days:
            scan_expected = active_point_count(session)
            complete_days = scan_days - set(
                incomplete_dates(
                    session,
                    source_id=source_row.id,
                    start=scan_start,
                    end=scan_end,
                    expected_points=scan_expected,
                )
            )
    project: dict[str, Any] = {
        "mode": "incremental_sync",
        "data_maturity": run.data_maturity,
        "bounds": dict(bounds),
        "stride": stride,
        "days": [],
    }
    imported_total = skipped_total = revision_total = 0
    current_day: date | None = None
    try:
        for day in dates:
            current_day = day
            wm.last_attempted_date = day
            wm.last_error = None
            if lease_check is not None:
                lease_check()
            session.commit()
            result = ocean_data.import_noaa(
                session,
                start_date=day,
                end_date=day,
                bounds=bounds,
                stride=stride,
                run_id=run_id,
                data_maturity=run.data_maturity,
                allow_final_revisions=True,
                require_complete=True,
                finalize_run=False,
                lease_check=lease_check,
            )
            expected = active_point_count(session)
            complete_points = session.scalar(
                select(func.count(func.distinct(Observation.point_id)))
                .join(MonitoringPoint, Observation.point_id == MonitoringPoint.id)
                .where(
                    Observation.source_id == source_row.id,
                    Observation.observed_on == day,
                    MonitoringPoint.kind == "analysis_cell",
                    MonitoringPoint.is_active.is_(True),
                )
            ) or 0
            if expected == 0 or complete_points != expected:
                raise ValueError(
                    f"{day.isoformat()} 完整性检查失败："
                    f"{complete_points}/{expected} 个活动网格"
                )
            wm = ensure_watermark(session, source_row.id)
            if advance_watermark:
                complete_days.add(day)
                cursor = (
                    wm.latest_complete_date + timedelta(days=1)
                    if wm.latest_complete_date is not None
                    else day
                )
                while cursor in complete_days:
                    wm.latest_complete_date = cursor
                    cursor += timedelta(days=1)
            wm.last_attempted_date = day
            wm.last_success_at = datetime.now(UTC)
            wm.last_error = None
            wm.revision_count += int(result.get("final_revision_count", 0))
            if lease_check is not None:
                lease_check()
            session.commit()
            imported_total += int(result.get("records_imported", 0))
            skipped_total += int(result.get("records_skipped", 0))
            revision_total += int(result.get("final_revision_count", 0))
            day_provenance = (session.get(ImportRun, run_id).provenance or {})
            project.setdefault("files", []).extend(day_provenance.get("files", []))
            project["days"].append(
                {
                    "date": day.isoformat(),
                    "records_imported": result.get("records_imported", 0),
                    "records_skipped": result.get("records_skipped", 0),
                    "final_revision_count": result.get("final_revision_count", 0),
                    "day_sha256": day_provenance.get("day_sha256", {}).get(
                        day.isoformat()
                    ),
                }
            )
        stored = session.get(ImportRun, run_id)
        if stored is None:
            raise ValueError("增量任务运行记录已丢失")
        stored.records_imported = imported_total
        stored.records_skipped = skipped_total
        stored.data_maturity = run.data_maturity
        project["records_imported"] = imported_total
        project["records_skipped"] = skipped_total
        project["final_revision_count"] = revision_total
        stored.provenance = project
        if lease_check is not None:
            lease_check()
        session.commit()
        return {
            "run_id": run_id,
            "status": "running",
            "dates": [day.isoformat() for day in dates],
            "records_imported": imported_total,
            "records_skipped": skipped_total,
            "final_revision_count": revision_total,
        }
    except Exception as exc:
        session.rollback()
        if isinstance(exc, LeaseLostError):
            raise
        failed = session.get(ImportRun, run_id)
        if failed is not None:
            failed.status = "failed"
            failed.finished_at = datetime.now(UTC)
            failed.error_message = str(exc)[:2000]
            failed.records_imported = imported_total
            failed.records_skipped = skipped_total
            if project.get("days"):
                project["records_imported"] = imported_total
                project["records_skipped"] = skipped_total
                project["final_revision_count"] = revision_total
                failed.provenance = project
        wm = ensure_watermark(session, source_row.id)
        wm.last_attempted_date = current_day or wm.last_attempted_date
        wm.last_error = str(exc)[:2000]
        session.commit()
        raise
