"""Synthetic, transaction-isolated tests for incremental watermarks and revisions."""

from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import delete, select, update

from app.models import (
    AuditLog,
    DataSource,
    ImportRun,
    IngestionWatermark,
    MonitoringPoint,
    Observation,
    SeaArea,
)
from app.services import incremental, job_manager, ocean_data

BOX = {"west": 120.0, "east": 125.0, "south": 25.0, "north": 30.0}


def csv_for(day: date, sst: float, *, note: str | None = None) -> bytes:
    extra_header = ",note" if note else ""
    extra_units = "," if note else ""
    extra_value = f",{note}" if note else ""
    return (
        f"time,zlev,latitude,longitude,sst,anom{extra_header}\n"
        f"UTC,m,degrees_north,degrees_east,degree_C,degree_C{extra_units}\n"
        f"{day.isoformat()}T12:00:00Z,0,29.125,123.125,{sst},0.5{extra_value}\n"
    ).encode()


def manifest_for(
    tmp_path: Path, day: date, sst: float, *, note: str | None = None
) -> dict:
    content = csv_for(day, sst, note=note)
    path = tmp_path / f"synthetic-{day.isoformat()}-{sst}.csv"
    path.write_bytes(content)
    _, counts = ocean_data.parse_noaa_csv(content, start=day, end=day, bounds=BOX)
    return {
        "local_path": str(path),
        "sha256": hashlib.sha256(content).hexdigest(),
        "start_date": day.isoformat(),
        "end_date": day.isoformat(),
        "counts": counts,
        "fixture": "synthetic test-only daily response",
    }


def multiday_manifest(
    tmp_path: Path, values: dict[date, float], name: str
) -> dict:
    lines = [
        "time,zlev,latitude,longitude,sst,anom",
        "UTC,m,degrees_north,degrees_east,degree_C,degree_C",
    ]
    for day, sst in sorted(values.items()):
        lines.append(
            f"{day.isoformat()}T12:00:00Z,0,29.125,123.125,{sst},0.5"
        )
    content = ("\n".join(lines) + "\n").encode()
    path = tmp_path / f"synthetic-{name}.csv"
    path.write_bytes(content)
    first, last = min(values), max(values)
    _, counts = ocean_data.parse_noaa_csv(
        content, start=first, end=last, bounds=BOX
    )
    return {
        "local_path": str(path),
        "sha256": hashlib.sha256(content).hexdigest(),
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
        "counts": counts,
        "fixture": "synthetic test-only daily response",
    }


def baseline(db_session, tmp_path: Path, monkeypatch, *, sst: float = 20.5) -> ImportRun:
    manifest = manifest_for(tmp_path, date(2024, 1, 1), sst)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [manifest])
    result = ocean_data.import_noaa(
        db_session,
        start_date="2024-01-01",
        end_date="2024-01-01",
        bounds=BOX,
        data_maturity="final",
    )
    run = db_session.get(ImportRun, result["id"])
    assert run is not None
    source_id = run.source_id
    row = incremental.ensure_watermark(db_session, source_id)
    row.latest_complete_date = date(2024, 1, 1)
    row.last_error = None
    db_session.commit()
    return run


def test_official_https_allowlist_rejects_mirrors() -> None:
    ocean_data.require_official_https(
        "https://coastwatch.pfeg.noaa.gov/erddap/griddap/x.csv"
    )
    with pytest.raises(ValueError, match="官方"):
        ocean_data.require_official_https("http://coastwatch.pfeg.noaa.gov/x")
    with pytest.raises(ValueError, match="官方"):
        ocean_data.require_official_https("https://example.com/x")
    with pytest.raises(ValueError, match="官方"):
        ocean_data.require_official_https(
            "https://user:pass@coastwatch.pfeg.noaa.gov/x"
        )


@pytest.mark.integration
def test_incremental_sync_advances_only_after_complete_day(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    day = date(2024, 1, 2)
    manifest = manifest_for(tmp_path, day, 21.0)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [manifest])
    job, run, created = job_manager.create_incremental_job(
        db_session,
        target_dates=[day],
        bounds=BOX,
        stride=8,
    )
    assert created is True
    db_session.commit()
    claimed = job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    )
    assert claimed is not None
    incremental.sync_incremental(
        db_session,
        run_id=run.id,
        target_dates=[day],
        bounds=BOX,
        stride=8,
    )
    assert job_manager.finish_job(
        db_session,
        job_id=job.id,
        worker_id="synthetic-incremental-worker",
    )
    db_session.refresh(run)
    watermark = db_session.scalars(select(IngestionWatermark)).one()
    assert watermark.latest_complete_date == day
    assert watermark.last_error is None
    assert run.status == "completed"
    assert db_session.scalar(select(Observation).where(Observation.observed_on == day)) is not None


@pytest.mark.integration
def test_complete_manual_import_initializes_null_watermark(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_session.execute(delete(IngestionWatermark))
    db_session.commit()
    day = date(2024, 2, 1)
    manifest = manifest_for(tmp_path, day, 19.5)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [manifest])
    result = ocean_data.import_noaa(
        db_session,
        start_date=day,
        end_date=day,
        bounds=BOX,
        data_maturity="final",
    )
    run = db_session.get(ImportRun, result["id"])
    row = db_session.scalars(select(IngestionWatermark)).one()
    assert row.latest_complete_date == day
    assert row.last_error is None
    assert run.provenance["watermark_initialized_to"] == day.isoformat()


@pytest.mark.integration
def test_incomplete_tail_import_does_not_initialize_watermark(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_session.execute(delete(IngestionWatermark))
    db_session.commit()
    first, second = date(2024, 2, 1), date(2024, 2, 2)
    source = db_session.scalar(
        select(DataSource).where(DataSource.code == ocean_data.SOURCE_CODE)
    )
    area = db_session.scalar(select(SeaArea).limit(1))
    assert source is not None and area is not None
    db_session.execute(
        update(MonitoringPoint)
        .where(
            MonitoringPoint.kind == "analysis_cell",
            MonitoringPoint.is_active.is_(True),
        )
        .values(is_active=False)
    )
    first_point = MonitoringPoint(
        area_id=area.id,
        name="SYNTHETIC WATERMARK POINT A",
        code="SYNTHETIC_WATERMARK_A",
        latitude=29.125,
        longitude=123.125,
        kind="analysis_cell",
        is_active=True,
    )
    second_point = MonitoringPoint(
        area_id=area.id,
        name="SYNTHETIC WATERMARK POINT B",
        code="SYNTHETIC_WATERMARK_B",
        latitude=29.375,
        longitude=123.375,
        kind="analysis_cell",
        is_active=True,
    )
    db_session.add_all([first_point, second_point])
    db_session.flush()
    db_session.add(
        Observation(
            point_id=first_point.id,
            source_id=source.id,
            observed_on=first,
            sst=19.5,
            quality_flag="SYNTHETIC_WATERMARK_FIXTURE",
        )
    )
    db_session.add(
        Observation(
            point_id=second_point.id,
            source_id=source.id,
            observed_on=first,
            sst=19.6,
            quality_flag="SYNTHETIC_WATERMARK_FIXTURE",
        )
    )
    db_session.add(
        Observation(
            point_id=first_point.id,
            source_id=source.id,
            observed_on=second,
            sst=19.7,
            quality_flag="SYNTHETIC_WATERMARK_FIXTURE",
        )
    )
    db_session.commit()
    result = ocean_data._initialize_watermark_after_full_import(
        db_session,
        source_id=source.id,
        start=first,
        end=second,
        data_maturity="final",
    )
    assert result is None
    assert db_session.scalars(select(IngestionWatermark)).all() == []


@pytest.mark.integration
def test_suffix_import_cannot_initialize_watermark_when_earlier_history_exists(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    db_session.execute(delete(IngestionWatermark))
    db_session.commit()
    later = date(2024, 2, 1)
    manifest = manifest_for(tmp_path, later, 20.0)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [manifest])
    ocean_data.import_noaa(
        db_session,
        start_date=later,
        end_date=later,
        bounds=BOX,
        data_maturity="final",
    )
    assert db_session.scalars(select(IngestionWatermark)).all() == []


@pytest.mark.integration
def test_incremental_failure_does_not_advance_or_insert_fake_data(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    day = date(2024, 1, 2)
    monkeypatch.setattr(
        ocean_data,
        "fetch_noaa",
        lambda **_: (_ for _ in ()).throw(RuntimeError("synthetic network down")),
    )
    job, run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[day],
        bounds=BOX,
        stride=8,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    with pytest.raises(RuntimeError, match="network down"):
        incremental.sync_incremental(
            db_session,
            run_id=run.id,
            target_dates=[day],
            bounds=BOX,
            stride=8,
        )
    db_session.refresh(run)
    watermark = db_session.scalars(select(IngestionWatermark)).one()
    assert watermark.latest_complete_date == date(2024, 1, 1)
    assert "network down" in (watermark.last_error or "")
    assert run.status == "failed"
    assert db_session.scalar(select(Observation).where(Observation.observed_on == day)) is None


@pytest.mark.integration
def test_incremental_failure_preserves_completed_day_evidence(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    first = date(2024, 1, 2)
    second = date(2024, 1, 3)
    manifest = manifest_for(tmp_path, first, 21.0)
    calls = {"count": 0}

    def fetch_sequence(**_):
        calls["count"] += 1
        if calls["count"] == 1:
            return [manifest]
        raise RuntimeError("synthetic second-day outage")

    monkeypatch.setattr(ocean_data, "fetch_noaa", fetch_sequence)
    job, run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[first, second],
        bounds=BOX,
        stride=8,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    with pytest.raises(RuntimeError, match="second-day outage"):
        incremental.sync_incremental(
            db_session,
            run_id=run.id,
            target_dates=[first, second],
            bounds=BOX,
            stride=8,
        )
    db_session.refresh(run)
    watermark = db_session.scalars(select(IngestionWatermark)).one()
    assert watermark.latest_complete_date == first
    assert run.status == "failed"
    assert run.records_imported == 1
    assert [day["date"] for day in run.provenance["days"]] == [first.isoformat()]


@pytest.mark.integration
def test_final_revision_updates_values_and_writes_before_after_audit(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch, sst=20.5)
    day = date(2024, 1, 1)
    revised = {**manifest_for(tmp_path, day, 21.0), "sha256": hashlib.sha256(csv_for(day, 21.0)).hexdigest()}
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [revised])
    job, run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[day],
        bounds=BOX,
        stride=8,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    incremental.sync_incremental(
        db_session,
        run_id=run.id,
        target_dates=[day],
        bounds=BOX,
        stride=8,
    )
    revision = db_session.scalars(
        select(AuditLog).where(AuditLog.action == "data.observation.final_revision")
    ).one()
    observation = db_session.scalars(select(Observation)).one()
    change = revision.details["changes"][0]
    assert observation.sst == 21.0
    assert change["before_sst"] == 20.5
    assert change["after_sst"] == 21.0
    assert revision.details["previous_sha256"] != revision.details["sha256"]


@pytest.mark.integration
def test_manual_reimport_does_not_record_unapplied_day_sha(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    day = date(2024, 1, 1)
    baseline(db_session, tmp_path, monkeypatch, sst=20.5)
    revised = manifest_for(tmp_path, day, 21.0)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [revised])
    result = ocean_data.import_noaa(
        db_session,
        start_date=day,
        end_date=day,
        bounds=BOX,
        data_maturity="final",
    )
    manual_run = db_session.get(ImportRun, result["id"])
    observation = db_session.scalars(select(Observation)).one()
    assert observation.sst == 20.5
    assert day.isoformat() not in manual_run.provenance["day_sha256"]

    job, refetch_run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[day],
        bounds=BOX,
        stride=8,
        advance_watermark=False,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    incremental.sync_incremental(
        db_session,
        run_id=refetch_run.id,
        target_dates=[day],
        bounds=BOX,
        stride=8,
        advance_watermark=False,
    )
    db_session.refresh(observation)
    assert observation.sst == 21.0
    assert db_session.scalars(
        select(AuditLog).where(
            AuditLog.action == "data.observation.final_revision"
        )
    ).one() is not None


@pytest.mark.integration
def test_final_refetch_upgrades_preliminary_quality_with_same_values(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    day = date(2024, 1, 1)
    baseline(db_session, tmp_path, monkeypatch, sst=20.5)
    observation = db_session.scalars(select(Observation)).one()
    observation.quality_flag = "provider_analysis_preliminary_range_checked"
    db_session.commit()
    revised = manifest_for(tmp_path, day, 20.5, note="final-metadata")
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [revised])
    job, run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[day],
        bounds=BOX,
        stride=8,
        advance_watermark=False,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    incremental.sync_incremental(
        db_session,
        run_id=run.id,
        target_dates=[day],
        bounds=BOX,
        stride=8,
        advance_watermark=False,
    )
    db_session.refresh(observation)
    assert observation.sst == 20.5
    assert observation.quality_flag == "provider_analysis_final_range_checked"
    audit = db_session.scalars(
        select(AuditLog).where(
            AuditLog.action == "data.observation.final_revision"
        )
    ).one()
    change = audit.details["changes"][0]
    assert change["before_quality_flag"].endswith("preliminary_range_checked")
    assert change["after_quality_flag"].endswith("final_range_checked")


@pytest.mark.integration
def test_refetch_revision_reads_day_hash_from_multiday_batch(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = date(2024, 1, 1)
    second = date(2024, 1, 2)
    original = multiday_manifest(
        tmp_path, {first: 20.5, second: 20.6}, "multiday-original"
    )
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [original])
    ocean_data.import_noaa(
        db_session,
        start_date=first,
        end_date=second,
        bounds=BOX,
        data_maturity="final",
    )
    run = db_session.scalar(
        select(ImportRun).order_by(ImportRun.id.desc()).limit(1)
    )
    assert run is not None
    watermark = incremental.ensure_watermark(db_session, run.source_id)
    watermark.latest_complete_date = second
    db_session.commit()

    revised = manifest_for(tmp_path, first, 21.0)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [revised])
    job, refetch_run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[first],
        bounds=BOX,
        stride=8,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    incremental.sync_incremental(
        db_session,
        run_id=refetch_run.id,
        target_dates=[first],
        bounds=BOX,
        stride=8,
    )
    audit = db_session.scalars(
        select(AuditLog).where(
            AuditLog.action == "data.observation.final_revision"
        )
    ).one()
    assert audit.details["previous_sha256"] == original["sha256"]
    assert audit.details["sha256"] == revised["sha256"]
    assert audit.details["changes"][0]["before_sst"] == 20.5
    assert audit.details["changes"][0]["after_sst"] == 21.0


@pytest.mark.integration
def test_status_reports_each_missing_day_after_watermark(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    result = incremental.status(db_session, through_date=date(2024, 1, 3))
    assert result["status"] == "update_available"
    assert result["watermark"]["latest_complete_date"] == date(2024, 1, 1)
    assert result["missing_dates"] == [
        date(2024, 1, 2),
        date(2024, 1, 3),
    ]


@pytest.mark.integration
def test_require_complete_rejects_partial_day_before_writing(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    point = db_session.scalar(select(MonitoringPoint))
    assert point is not None
    db_session.add(
        MonitoringPoint(
            name="SYNTHETIC second grid",
            code="SYNTHETIC_SECOND_GRID",
            latitude=28.125,
            longitude=123.125,
            area_id=point.area_id,
            kind="analysis_cell",
            is_active=True,
        )
    )
    db_session.commit()
    manifest = manifest_for(tmp_path, date(2024, 1, 2), 21.0)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [manifest])
    with pytest.raises(ValueError, match="拒绝写入不完整日期"):
        ocean_data.import_noaa(
            db_session,
            start_date="2024-01-02",
            end_date="2024-01-02",
            bounds=BOX,
            stride=8,
            require_complete=True,
        )
    assert (
        db_session.scalar(
            select(Observation).where(Observation.observed_on == date(2024, 1, 2))
        )
        is None
    )


@pytest.mark.integration
def test_same_sha_refetch_does_not_rewrite_or_audit(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch, sst=20.5)
    manifest = manifest_for(tmp_path, date(2024, 1, 1), 20.5)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [manifest])
    job, run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[date(2024, 1, 1)],
        bounds=BOX,
        stride=8,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    incremental.sync_incremental(
        db_session,
        run_id=run.id,
        target_dates=[date(2024, 1, 1)],
        bounds=BOX,
        stride=8,
    )
    db_session.refresh(run)
    assert run.records_imported == 0 and run.records_skipped == 1
    assert (
        db_session.scalar(
            select(AuditLog).where(
                AuditLog.action == "data.observation.final_revision"
            )
        )
        is None
    )


@pytest.mark.integration
def test_status_is_up_to_date_when_target_is_not_after_watermark(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    result = incremental.status(db_session, through_date=date(2024, 1, 1))
    assert result["status"] == "up_to_date"
    assert result["missing_dates"] == []


@pytest.mark.integration
def test_refetch_older_day_does_not_regress_watermark(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    row = db_session.scalar(select(IngestionWatermark))
    assert row is not None
    row.latest_complete_date = date(2024, 1, 2)
    db_session.commit()
    manifest = manifest_for(tmp_path, date(2024, 1, 1), 20.5)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [manifest])
    job, run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[date(2024, 1, 1)],
        bounds=BOX,
        stride=8,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    incremental.sync_incremental(
        db_session,
        run_id=run.id,
        target_dates=[date(2024, 1, 1)],
        bounds=BOX,
        stride=8,
    )
    db_session.refresh(row)
    assert row.latest_complete_date == date(2024, 1, 2)


@pytest.mark.integration
def test_refetch_newer_day_does_not_skip_intermediate_dates(
    db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline(db_session, tmp_path, monkeypatch)
    target = date(2024, 1, 5)
    manifest = manifest_for(tmp_path, target, 21.0)
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [manifest])
    job, run, _ = job_manager.create_incremental_job(
        db_session,
        target_dates=[target],
        bounds=BOX,
        stride=8,
        advance_watermark=False,
    )
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="synthetic-incremental-worker"
    ) is not None
    incremental.sync_incremental(
        db_session,
        run_id=run.id,
        target_dates=[target],
        bounds=BOX,
        stride=8,
        advance_watermark=False,
    )
    row = db_session.scalar(select(IngestionWatermark))
    assert row is not None
    assert row.latest_complete_date == date(2024, 1, 1)
    missing = incremental.status(db_session, through_date=target)
    assert missing["missing_dates"] == [
        date(2024, 1, 2),
        date(2024, 1, 3),
        date(2024, 1, 4),
    ]


@pytest.mark.integration
def test_status_uninitialized_with_no_active_points(
    db_session,
) -> None:
    db_session.execute(delete(IngestionWatermark))
    db_session.commit()
    result = incremental.status(db_session, through_date=date(2024, 1, 2))
    assert result["initialized"] is False
    assert result["expected_points"] == 0
    assert result["status"] == "uninitialized"


def test_official_host_allowlist_includes_psl_and_rejects_ports() -> None:
    ocean_data.require_official_https("https://psl.noaa.gov/thredds/file.nc")
    with pytest.raises(ValueError, match="官方"):
        ocean_data.require_official_https("https://psl.noaa.gov:8443/file.nc")


def test_endpoint_padding_still_reaches_official_mirror(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = date(2024, 1, 2)
    padding = csv_for(date(2024, 1, 1), 20.5)
    mirror = csv_for(target, 20.8)
    monkeypatch.setattr(
        ocean_data,
        "_psl_gap_csv",
        lambda *_: (mirror, [{"fixture": "synthetic official mirror"}]),
    )
    merged, _, repaired, counts = ocean_data._complete_dates(
        padding,
        first=target,
        last=target,
        box=BOX,
        snapped=(123.125, 123.125, 29.125, 29.125),
        stride=8,
        directory=tmp_path,
        filename="synthetic-erddap.csv",
    )
    records, _ = ocean_data.parse_noaa_csv(
        merged,
        start=target,
        end=target,
        bounds=BOX,
    )
    assert counts["outside_time_rows"] == 1
    assert repaired == [target.isoformat()]
    assert [(row.observed_on, row.sst) for row in records] == [(target, 20.8)]
