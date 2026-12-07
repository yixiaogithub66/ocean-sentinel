"""Full-grid forecast evaluation: orchestration, persistence and API boundaries."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    DataSource,
    Forecast,
    ForecastCellMetric,
    ForecastEvalRun,
    ForecastRun,
    MonitoringPoint,
    Observation,
    SeaArea,
    WorkerJob,
)
from app.services.forecast_evaluation import (
    CellInput,
    LeaseLostError,
    _snapshot_digest,
    evaluate_cell,
    run_forecast_evaluation,
)
from app.services.forecasting import backtest_and_predict

pytestmark = pytest.mark.integration


def test_snapshot_digest_detects_value_swap_with_unchanged_totals() -> None:
    days = [date(2024, 1, 1), date(2024, 1, 2)]
    first = [
        CellInput(1, days, [10.0, 20.0], 3),
        CellInput(2, days, [30.0, 40.0], 3),
    ]
    swapped = [
        CellInput(1, days, [30.0, 20.0], 3),
        CellInput(2, days, [10.0, 40.0], 3),
    ]
    assert sum(sum(cell.values) for cell in first) == sum(
        sum(cell.values) for cell in swapped
    )
    assert _snapshot_digest(first) != _snapshot_digest(swapped)


def make_points(db_session: Session, count: int = 2) -> list[MonitoringPoint]:
    area = db_session.scalar(select(SeaArea).limit(1))
    source = db_session.scalar(
        select(DataSource).where(DataSource.code == "noaa-oisst-v2.1-final")
    )
    assert area is not None
    assert source is not None
    points = []
    for index in range(count):
        point = MonitoringPoint(
            area_id=area.id,
            name=f"SYNTHETIC EVAL GRID {index}",
            code=f"SYNTHETIC_EVAL_GRID_{index}",
            latitude=25.125 + index * 0.25,
            longitude=120.125 + index * 0.25,
            kind="analysis_cell",
            is_active=True,
        )
        db_session.add(point)
        points.append(point)
    db_session.flush()
    for index, point in enumerate(points):
        db_session.add(
            Observation(
                point_id=point.id,
                source_id=source.id,
                observed_on=date(2024, 12, 31),
                sst=20.0 + index,
                quality_flag="SYNTHETIC_FORECAST_EVAL_FIXTURE",
            )
        )
    db_session.commit()
    return points


def fake_result(point_id: int, *, failed: bool = False) -> dict:
    if failed:
        return {
            "point_id": point_id,
            "status": "failed",
            "selected_model": None,
            "trained_until": None,
            "test_origin_count": 0,
            "selected_mae": None,
            "baseline_mae": None,
            "model_mae": None,
            "skill": None,
            "metrics": {},
            "parameters": {},
            "forecasts": [],
            "error_message": "synthetic cell failure",
        }
    return {
        "point_id": point_id,
        "status": "completed",
        "selected_model": "hist_gradient_boosting_delta",
        "trained_until": "2024-12-31",
        "test_origin_count": 30,
        "selected_mae": 0.2,
        "baseline_mae": 0.3,
        "model_mae": 0.25,
        "skill": 0.333333,
        "metrics": {"fixture": "synthetic evaluation fixture"},
        "parameters": {"fixture": "synthetic parameters"},
        "forecasts": [
            {
                "target_date": f"2025-01-0{horizon}",
                "horizon": horizon,
                "predicted_sst": 20.0 + horizon,
                "lower_bound": 19.5 + horizon,
                "upper_bound": 20.5 + horizon,
            }
            for horizon in range(1, 4)
        ],
        "error_message": None,
    }


def test_run_forecast_evaluation_persists_success_and_failure(
    db_session: Session,
) -> None:
    points = make_points(db_session)
    eval_run = ForecastEvalRun(horizon=3, status="pending", requested_points=2)
    db_session.add(eval_run)
    db_session.commit()

    def runner(cell: CellInput) -> dict:
        return fake_result(cell.point_id, failed=cell.point_id == points[1].id)

    summary = run_forecast_evaluation(
        db_session,
        eval_run_id=eval_run.id,
        max_workers=1,
        cell_runner=runner,
    )
    db_session.refresh(eval_run)
    metrics = db_session.scalars(
        select(ForecastCellMetric)
        .where(ForecastCellMetric.eval_run_id == eval_run.id)
        .order_by(ForecastCellMetric.point_id)
    ).all()
    assert summary["completed_points"] == 1
    assert summary["failed_points"] == 1
    assert summary["selected_mae_mean"] == 0.2
    assert eval_run.status == "completed"
    assert eval_run.completed_points == 1 and eval_run.failed_points == 1
    assert [item.status for item in metrics] == ["completed", "failed"]


def test_evaluate_cell_returns_failed_result_instead_of_aborting_grid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args, **kwargs):
        raise ValueError("synthetic insufficient history")

    monkeypatch.setattr(
        "app.services.forecast_evaluation.backtest_and_predict",
        fail,
    )
    result = evaluate_cell(CellInput(7, [], [], 3))
    assert result["status"] == "failed"
    assert "insufficient history" in result["error_message"]


def test_evaluate_cell_matches_validated_single_cell_algorithm() -> None:
    start = date(2024, 1, 1)
    days = [start + timedelta(days=index) for index in range(275)]
    values = [
        20.0 + 2.0 * math.sin(index / 20.0) + 0.15 * math.sin(index / 3.0)
        for index in range(len(days))
    ]

    expected_metrics, _, expected_parameters = backtest_and_predict(
        days, values, horizon=3
    )
    result = evaluate_cell(CellInput(73, days, values, 3))

    assert result["status"] == "completed"
    assert result["selected_model"] == (
        expected_parameters["selected_models_by_horizon"][0]
        if len(set(expected_parameters["selected_models_by_horizon"])) == 1
        else "horizon_selected_persistence_hgb"
    )
    for key in ("selected_mae", "baseline_mae", "model_mae"):
        assert result[key] == pytest.approx(expected_metrics[key], abs=1e-6)
    assert result["metrics"]["selected_mae"] == pytest.approx(
        expected_metrics["selected_mae"], abs=1e-6
    )
    assert result["metrics"]["baseline_mae"] == pytest.approx(
        expected_metrics["baseline_mae"], abs=1e-6
    )
    assert result["metrics"]["model_mae"] == pytest.approx(
        expected_metrics["model_mae"], abs=1e-6
    )
    for horizon in range(1, 4):
        expected = expected_metrics["per_horizon"][str(horizon)]
        actual = result["metrics"]["per_horizon"][str(horizon)]
        assert actual["test_interval_coverage"] == pytest.approx(
            expected["test_interval_coverage"], abs=1e-6
        )
        assert actual["test"]["selected"]["mae"] == pytest.approx(
            expected["test"]["selected"]["mae"], abs=1e-6
        )
        assert actual["test"]["persistence"]["mae"] == pytest.approx(
            expected["test"]["persistence"]["mae"], abs=1e-6
        )


def test_completed_cells_are_reused_when_evaluation_resumes(
    db_session: Session,
) -> None:
    points = make_points(db_session, 2)
    eval_run = ForecastEvalRun(horizon=1, status="running", requested_points=2)
    db_session.add(eval_run)
    db_session.flush()
    completed = ForecastCellMetric(
        eval_run_id=eval_run.id,
        point_id=points[0].id,
        status="completed",
        selected_model="persistence",
        trained_until=date(2024, 12, 31),
        test_origin_count=10,
        selected_mae=0.1,
        baseline_mae=0.2,
        model_mae=0.15,
        skill=0.5,
        metrics={"fixture": "already completed"},
    )
    db_session.add(completed)
    db_session.commit()
    calls: list[int] = []

    def runner(cell: CellInput) -> dict:
        calls.append(cell.point_id)
        return fake_result(cell.point_id)

    summary = run_forecast_evaluation(
        db_session,
        eval_run_id=eval_run.id,
        max_workers=1,
        cell_runner=runner,
    )

    assert calls == [points[1].id]
    assert summary["requested_points"] == 2
    assert summary["completed_points"] == 2
    db_session.refresh(completed)
    assert completed.metrics == {"fixture": "already completed"}


def test_all_failed_cells_never_masquerade_as_completed_run(
    db_session: Session,
) -> None:
    points = make_points(db_session, 1)
    eval_run = ForecastEvalRun(horizon=1, status="pending")
    db_session.add(eval_run)
    db_session.commit()

    with pytest.raises(RuntimeError, match="全部格点回测失败"):
        run_forecast_evaluation(
            db_session,
            eval_run_id=eval_run.id,
            max_workers=1,
            cell_runner=lambda cell: fake_result(
                cell.point_id, failed=cell.point_id == points[0].id
            ),
        )

    db_session.refresh(eval_run)
    assert eval_run.status == "failed"
    assert eval_run.failed_points == 1
    assert eval_run.completed_points == 0


def test_completed_cells_persist_forecast_runs_and_outputs(
    db_session: Session,
) -> None:
    point = make_points(db_session, 1)[0]
    job = WorkerJob(
        job_type="forecast_eval",
        status="running",
        idempotency_key="synthetic-grid-eval-persistence",
        lease_owner="synthetic-worker",
        lease_expires_at=datetime.now(UTC) + timedelta(minutes=5),
        attempt_count=1,
        max_attempts=3,
        payload={"horizon": 3},
    )
    db_session.add(job)
    db_session.flush()
    eval_run = ForecastEvalRun(
        horizon=3,
        status="pending",
        job_id=job.id,
    )
    db_session.add(eval_run)
    db_session.commit()

    run_forecast_evaluation(
        db_session,
        eval_run_id=eval_run.id,
        worker_id="synthetic-worker",
        max_workers=1,
        cell_runner=lambda cell: fake_result(cell.point_id),
    )

    forecast_run = db_session.scalars(
        select(ForecastRun).where(ForecastRun.job_id == job.id)
    ).one()
    assert forecast_run.point_id == point.id
    assert forecast_run.status == "completed"
    assert forecast_run.trained_until == date(2024, 12, 31)
    assert forecast_run.parameters == {"fixture": "synthetic parameters"}
    forecasts = db_session.scalars(
        select(Forecast)
        .where(Forecast.run_id == forecast_run.id)
        .order_by(Forecast.horizon)
    ).all()
    assert [row.horizon for row in forecasts] == [1, 2, 3]
    assert [row.predicted_sst for row in forecasts] == [21.0, 22.0, 23.0]


def test_evaluation_freezes_snapshot_and_persists_partial_progress(
    db_session: Session,
) -> None:
    points = make_points(db_session, 2)
    eval_run = ForecastEvalRun(horizon=1, status="pending")
    db_session.add(eval_run)
    db_session.commit()
    calls = 0

    def interrupted(cell: CellInput) -> dict:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("synthetic interruption")
        return fake_result(cell.point_id)

    with pytest.raises(RuntimeError, match="synthetic interruption"):
        run_forecast_evaluation(
            db_session,
            eval_run_id=eval_run.id,
            max_workers=1,
            cell_runner=interrupted,
        )

    db_session.refresh(eval_run)
    assert eval_run.status == "failed"
    assert eval_run.requested_points == 2
    assert eval_run.completed_points == 1
    assert eval_run.failed_points == 0
    assert eval_run.parameters["point_ids"] == [point.id for point in points]
    assert eval_run.parameters["data_cutoff"] == "2024-12-31"
    assert eval_run.parameters["observation_count"] == 2
    assert eval_run.summary["partial"] is True

    source = db_session.scalar(
        select(DataSource).where(DataSource.code == "noaa-oisst-v2.1-final")
    )
    db_session.add(
        Observation(
            point_id=points[0].id,
            source_id=source.id,
            observed_on=date(2025, 1, 1),
            sst=25.0,
            quality_flag="SYNTHETIC_AFTER_SNAPSHOT",
        )
    )
    eval_run.status = "pending"
    db_session.commit()
    observed_lengths: list[int] = []

    def resume(cell: CellInput) -> dict:
        observed_lengths.append(len(cell.days))
        return fake_result(cell.point_id)

    run_forecast_evaluation(
        db_session,
        eval_run_id=eval_run.id,
        max_workers=1,
        cell_runner=resume,
    )
    assert observed_lengths == [1]
    db_session.refresh(eval_run)
    assert eval_run.status == "completed"
    assert eval_run.completed_points == 2


def test_expired_or_foreign_worker_cannot_write_evaluation_results(
    db_session: Session,
) -> None:
    make_points(db_session, 1)
    job = WorkerJob(
        job_type="forecast_eval",
        status="running",
        idempotency_key="synthetic-grid-eval-fencing",
        lease_owner="active-worker",
        lease_expires_at=datetime.now(UTC) + timedelta(minutes=5),
        attempt_count=1,
        max_attempts=3,
        payload={"horizon": 1},
    )
    db_session.add(job)
    db_session.flush()
    eval_run = ForecastEvalRun(horizon=1, status="pending", job_id=job.id)
    db_session.add(eval_run)
    db_session.commit()

    with pytest.raises(LeaseLostError, match="租约已失效"):
        run_forecast_evaluation(
            db_session,
            eval_run_id=eval_run.id,
            worker_id="stale-worker",
            max_workers=1,
            cell_runner=lambda cell: fake_result(cell.point_id),
        )

    assert (
        db_session.scalar(
            select(ForecastCellMetric).where(
                ForecastCellMetric.eval_run_id == eval_run.id
            )
        )
        is None
    )


def test_forecast_list_excludes_eval_outputs_unless_requested(
    client,
    auth_headers,
    db_session: Session,
) -> None:
    point = make_points(db_session, 1)[0]
    eval_run = ForecastEvalRun(horizon=1, status="completed")
    db_session.add(eval_run)
    db_session.flush()
    db_session.add_all(
        [
            ForecastRun(
                point_id=point.id,
                eval_run_id=eval_run.id,
                model_name="persistence",
                status="completed",
                trained_until=date(2024, 12, 31),
                horizon=1,
            ),
            ForecastRun(
                point_id=point.id,
                model_name="persistence",
                status="completed",
                trained_until=date(2024, 12, 31),
                horizon=1,
            ),
        ]
    )
    db_session.commit()

    default = client.get("/api/v1/forecasts", headers=auth_headers["viewer"])
    included = client.get(
        "/api/v1/forecasts?include_eval=true",
        headers=auth_headers["viewer"],
    )
    assert default.status_code == 200 and len(default.json()["runs"]) == 1
    assert default.json()["runs"][0]["eval_run_id"] is None
    assert included.status_code == 200 and len(included.json()["runs"]) == 2


def test_forecast_eval_api_creates_one_job_and_is_viewer_read_only(
    client, auth_headers
) -> None:
    viewer = client.post(
        "/api/v1/forecasts/evaluate",
        headers=auth_headers["viewer"],
        json={"horizon": 3},
    )
    assert viewer.status_code == 403
    accepted = client.post(
        "/api/v1/forecasts/evaluate",
        headers=auth_headers["analyst"],
        json={"horizon": 3},
    )
    assert accepted.status_code == 202
    body = accepted.json()
    assert body["status"] == "pending"
    assert body["job_id"] and body["eval_run_id"]
    repeated = client.post(
        "/api/v1/forecasts/evaluate",
        headers=auth_headers["analyst"],
        json={"horizon": 3},
    )
    assert repeated.status_code == 202
    assert repeated.json()["eval_run_id"] == body["eval_run_id"]
    runs = client.get(
        "/api/v1/forecasts/evaluations", headers=auth_headers["viewer"]
    )
    assert runs.status_code == 200
    assert runs.json()[0]["id"] == body["eval_run_id"]
    summary = client.get(
        "/api/v1/forecasts/grid-summary", headers=auth_headers["viewer"]
    )
    assert summary.status_code == 200
    assert summary.json()["run"]["id"] == body["eval_run_id"]
    assert summary.json()["cells"] == []


def test_grid_summary_view_exposes_completed_cell_metrics(
    db_session: Session,
) -> None:
    point = make_points(db_session, 1)[0]
    eval_run = ForecastEvalRun(horizon=3, status="pending")
    db_session.add(eval_run)
    db_session.flush()
    db_session.add(
        ForecastCellMetric(
            eval_run_id=eval_run.id,
            point_id=point.id,
            status="completed",
            selected_model="persistence",
            trained_until=date(2024, 12, 31),
            test_origin_count=30,
            selected_mae=0.2,
            baseline_mae=0.3,
            model_mae=0.25,
            skill=0.333333,
            metrics={"fixture": "synthetic"},
        )
    )
    db_session.commit()
    row = db_session.execute(
        __import__("sqlalchemy").text(
            "SELECT point_name, cell_status, selected_mae "
            "FROM v_forecast_grid_summary WHERE eval_run_id=:id"
        ),
        {"id": eval_run.id},
    ).mappings().one()
    assert row["point_name"] == point.name
    assert row["cell_status"] == "completed"
    assert row["selected_mae"] == 0.2
