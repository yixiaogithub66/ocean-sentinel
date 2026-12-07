"""Database-backed worker lease and state-machine boundaries."""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app import worker
from app.services import job_manager

pytestmark = pytest.mark.integration

PAYLOAD_DATE = date(2024, 1, 1)
PAYLOAD_END = date(2024, 1, 2)
PAYLOAD_BOUNDS = {"west": 120.0, "east": 125.0, "south": 25.0, "north": 30.0}


def create_import(session: Session, **overrides):
    values = {
        "start_date": PAYLOAD_DATE,
        "end_date": PAYLOAD_END,
        "bounds": PAYLOAD_BOUNDS,
        "stride": 8,
    }
    values.update(overrides)
    return job_manager.create_import_job(session, **values)


def test_create_claim_finish_syncs_business_run(db_session: Session) -> None:
    job, run, created = create_import(db_session)
    assert created is True and job.status == "queued" and run.status == "pending"
    db_session.commit()

    claimed = job_manager.claim_job(db_session, worker_id="worker-a", lease_seconds=60)
    assert claimed is not None and claimed.id == job.id
    assert claimed.attempt_count == 1
    db_session.refresh(run)
    assert run.status == "running"

    assert job_manager.finish_job(db_session, job_id=job.id, worker_id="worker-a")
    db_session.refresh(job)
    db_session.refresh(run)
    assert job.status == "completed" and run.status == "completed"
    assert job.finished_at is not None


def test_duplicate_active_import_reuses_job_and_run(db_session: Session) -> None:
    first_job, first_run, created = create_import(db_session)
    assert created is True
    db_session.commit()

    second_job, second_run, second_created = create_import(db_session)
    assert second_created is False
    assert second_job.id == first_job.id and second_run.id == first_run.id


def test_second_distinct_active_import_is_rejected(db_session: Session) -> None:
    create_import(db_session)
    db_session.commit()
    with pytest.raises(job_manager.JobConflictError):
        create_import(
            db_session,
            start_date=date(2024, 2, 1),
            end_date=date(2024, 2, 2),
        )
    db_session.rollback()


def test_expired_lease_is_reclaimed_then_fails_at_max_attempts(db_session: Session) -> None:
    job, run, _ = create_import(db_session, max_attempts=2)
    db_session.commit()
    first = job_manager.claim_job(db_session, worker_id="worker-a", lease_seconds=60)
    assert first is not None and first.attempt_count == 1
    job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()

    second = job_manager.claim_job(db_session, worker_id="worker-b", lease_seconds=60)
    assert second is not None and second.attempt_count == 2
    db_session.refresh(run)
    assert run.status == "running"
    job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()

    assert job_manager.claim_job(db_session, worker_id="worker-c", lease_seconds=60) is None
    db_session.refresh(job)
    db_session.refresh(run)
    assert job.status == "failed"
    assert run.status == "failed"
    assert "最大尝试次数" in (job.error_message or "")


def test_last_attempt_lease_loss_does_not_regress_completed_run(
    db_session: Session,
) -> None:
    job, run, _ = create_import(db_session, max_attempts=1)
    db_session.commit()
    assert (
        job_manager.claim_job(db_session, worker_id="worker-a", lease_seconds=60)
        is not None
    )
    run.status = "completed"
    run.finished_at = datetime.now(UTC)
    job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()

    assert job_manager.claim_job(db_session, worker_id="worker-b") is None
    db_session.refresh(job)
    db_session.refresh(run)
    assert job.status == "completed"
    assert run.status == "completed"


def test_lease_check_is_fail_closed() -> None:
    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def scalar(self, *_args, **_kwargs):
            return None

    check = job_manager.make_lease_check(
        lambda: FakeSession(),
        job_id=1,
        worker_id="worker-a",
    )
    with pytest.raises(job_manager.LeaseLostError):
        check()


def test_heartbeat_requires_current_lease_owner(db_session: Session) -> None:
    job, _, _ = create_import(db_session)
    db_session.commit()
    claimed = job_manager.claim_job(db_session, worker_id="worker-a", lease_seconds=60)
    assert claimed is not None
    old_expiry = job.lease_expires_at
    assert job_manager.heartbeat(
        db_session,
        job_id=job.id,
        worker_id="worker-a",
        lease_seconds=120,
    )
    db_session.refresh(job)
    assert job.lease_expires_at is not None
    assert old_expiry is not None and job.lease_expires_at > old_expiry
    assert not job_manager.heartbeat(
        db_session,
        job_id=job.id,
        worker_id="worker-b",
        lease_seconds=120,
    )


def test_expired_lease_cannot_finish_or_fail(db_session: Session) -> None:
    job, run, _ = create_import(db_session)
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="worker-a", lease_seconds=60
    ) is not None
    job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    assert not job_manager.finish_job(
        db_session, job_id=job.id, worker_id="worker-a"
    )
    assert not job_manager.fail_job(
        db_session,
        job_id=job.id,
        worker_id="worker-a",
        message="late failure",
        retryable=False,
    )
    db_session.refresh(job)
    db_session.refresh(run)
    assert job.status == "running" and run.status == "running"


def test_reclaimed_job_does_not_regress_completed_business_run(
    db_session: Session,
) -> None:
    job, run, _ = create_import(db_session)
    db_session.commit()
    assert job_manager.claim_job(
        db_session, worker_id="worker-a", lease_seconds=60
    ) is not None
    run.status = "completed"
    run.finished_at = datetime.now(UTC)
    job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()
    replacement = job_manager.claim_job(
        db_session, worker_id="worker-b", lease_seconds=60
    )
    assert replacement is not None and replacement.attempt_count == 2
    db_session.refresh(run)
    assert run.status == "completed"
    assert job_manager.finish_job(
        db_session, job_id=job.id, worker_id="worker-b"
    )
    db_session.refresh(job)
    assert job.status == "completed"


def test_retryable_failure_returns_business_run_to_pending(db_session: Session) -> None:
    job, run, _ = create_import(db_session, max_attempts=2)
    db_session.commit()
    assert job_manager.claim_job(db_session, worker_id="worker-a") is not None
    assert job_manager.fail_job(
        db_session,
        job_id=job.id,
        worker_id="worker-a",
        message="synthetic retry",
        retryable=True,
    )
    db_session.refresh(job)
    db_session.refresh(run)
    assert job.status == "retrying" and run.status == "pending"

    claimed = job_manager.claim_job(db_session, worker_id="worker-b")
    assert claimed is not None and claimed.attempt_count == 2
    assert job_manager.fail_job(
        db_session,
        job_id=job.id,
        worker_id="worker-b",
        message="synthetic terminal failure",
        retryable=True,
    )
    db_session.refresh(job)
    db_session.refresh(run)
    assert job.status == "failed" and run.status == "failed"
    assert run.error_message == "synthetic terminal failure"


def test_new_job_after_terminal_uses_fresh_key(db_session: Session) -> None:
    first_job, _, _ = create_import(db_session)
    db_session.commit()
    assert job_manager.claim_job(db_session, worker_id="worker-a") is not None
    assert job_manager.finish_job(db_session, job_id=first_job.id, worker_id="worker-a")
    second_job, _, created = create_import(db_session)
    assert created is True
    assert second_job.id != first_job.id
    assert second_job.idempotency_key != first_job.idempotency_key


def test_worker_health_marker_is_updated(monkeypatch, tmp_path) -> None:
    marker = tmp_path / "worker-health"
    monkeypatch.setattr(worker, "HEALTH_FILE", marker)

    worker._mark_healthy()

    assert marker.exists()


def test_incremental_job_is_idempotent_and_blocks_other_active_imports(
    db_session: Session,
) -> None:
    first, first_run, created = job_manager.create_incremental_job(
        db_session,
        target_dates=[date(2024, 3, 1), date(2024, 3, 2)],
        bounds=PAYLOAD_BOUNDS,
        stride=8,
    )
    assert created is True and first_run.data_maturity == "final"
    db_session.commit()
    repeated, repeated_run, repeated_created = job_manager.create_incremental_job(
        db_session,
        target_dates=[date(2024, 3, 2), date(2024, 3, 1)],
        bounds=PAYLOAD_BOUNDS,
        stride=8,
    )
    assert repeated_created is False
    assert repeated.id == first.id and repeated_run.id == first_run.id
    with pytest.raises(job_manager.JobConflictError):
        job_manager.create_incremental_job(
            db_session,
            target_dates=[date(2024, 4, 1)],
            bounds=PAYLOAD_BOUNDS,
            stride=8,
        )


def test_import_and_incremental_jobs_cannot_be_active_together(
    db_session: Session,
) -> None:
    create_import(db_session)
    db_session.commit()
    with pytest.raises(job_manager.JobConflictError):
        job_manager.create_incremental_job(
            db_session,
            target_dates=[date(2024, 6, 1)],
            bounds=PAYLOAD_BOUNDS,
            stride=8,
        )
    db_session.rollback()


def test_incremental_job_rejects_unknown_maturity(db_session: Session) -> None:
    with pytest.raises(ValueError, match="data_maturity"):
        job_manager.create_incremental_job(
            db_session,
            target_dates=[date(2024, 5, 1)],
            bounds=PAYLOAD_BOUNDS,
            stride=8,
            data_maturity="unknown",
        )
