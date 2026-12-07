"""Science boundary tests. All generated values are explicitly synthetic fixtures.

PostgreSQL tests use conftest's ocean_sentinel_test outer rollback transaction.
No test writes synthetic observations to the application database.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Alert, AlertRule, Forecast, ForecastRun, ImportRun, MonitoringPoint, Observation
from app.schemas import ImportRequest
from app.services import forecasting, job_manager, ocean_data
from app.services.alerts import evaluate_alerts, rule_matches

SYNTHETIC_CSV = b"time,zlev,latitude,longitude,sst,anom\nUTC,m,degrees_north,degrees_east,degree_C,degree_C\n2024-01-01T12:00:00Z,0,29.125,123.125,20.5,2.5\n2024-01-02T12:00:00Z,0,29.125,123.125,21.0,3.0\n"
BOX = {"west": 120.0, "east": 125.0, "south": 25.0, "north": 30.0}


def test_grid_centres_snap_inwards_and_encode_brackets() -> None:
    start, end, _, grid = ocean_data.normalize_request(
        "2023-01-01", "2023-12-31", ocean_data.DEFAULT_BOUNDS, 8
    )
    assert grid == (105.125, 134.875, 5.125, 39.875)
    url = ocean_data.build_erddap_url(start, end, grid, 8)
    assert "%5B" in url and "[" not in url


@pytest.mark.parametrize(
    "bounds,stride",
    [
        ({**BOX, "west": float("nan")}, 8),
        ({**BOX, "east": 119}, 8),
        (BOX, 0),
        (BOX, True),
        (ocean_data.DEFAULT_BOUNDS, 1),
    ],
)
def test_import_size_and_coordinate_validation(bounds: dict[str, float], stride: int) -> None:
    with pytest.raises(ValueError):
        ocean_data.normalize_request("2023-01-01", "2025-12-31", bounds, stride)


def test_recommended_three_year_import_window_is_accepted() -> None:
    request = ImportRequest(start_date="2023-01-01", end_date="2025-12-31", stride=8)
    assert (request.end_date - request.start_date).days + 1 == 1096
    ocean_data.normalize_request(
        request.start_date,
        request.end_date,
        ocean_data.DEFAULT_BOUNDS,
        request.stride,
    )


def test_parse_real_format_masks_land_and_missing_anomaly() -> None:
    content = (
        SYNTHETIC_CSV
        + b"2024-01-02T12:00:00Z,0,27.125,123.125,NaN,NaN\n2024-01-02T12:00:00Z,0,27.125,121.125,25.1,NaN\n"
    )
    rows, counts = ocean_data.parse_noaa_csv(
        content, start=date(2024, 1, 1), end=date(2024, 1, 2), bounds=BOX
    )
    assert len(rows) == 3 and counts["missing_sst_rows"] == 1
    assert rows[-1].anomaly is None and counts["missing_anomaly_rows"] == 1


def test_parser_rejects_duplicate_and_out_of_bounds() -> None:
    with pytest.raises(ValueError, match="重复"):
        ocean_data.parse_noaa_csv(
            SYNTHETIC_CSV + SYNTHETIC_CSV.splitlines(keepends=True)[-1],
            start=date(2024, 1, 1),
            end=date(2024, 1, 2),
            bounds=BOX,
        )
    with pytest.raises(ValueError, match="范围之外"):
        ocean_data.parse_noaa_csv(
            SYNTHETIC_CSV, start=date(2024, 1, 1), end=date(2024, 1, 2), bounds={**BOX, "east": 122}
        )


def test_cache_requires_checksum_and_identical_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def fake_download(url: str, **_: Any) -> tuple[bytes, dict[str, str]]:
        calls.append(url)
        return (b"{}" if "/info/" in url else SYNTHETIC_CSV), {}

    monkeypatch.setattr(ocean_data, "_download_bytes", fake_download)
    kwargs = {"start_date": "2024-01-01", "end_date": "2024-01-02", "bounds": BOX, "cache_dir": tmp_path}
    manifests = ocean_data.fetch_noaa(**kwargs)
    ocean_data.fetch_noaa(**kwargs)
    assert len([url for url in calls if "/griddap/" in url]) == 1
    # A subrange is selected locally with the same source hash and no new HTTP call.
    subset = ocean_data.fetch_noaa(**{**kwargs, "start_date": "2024-01-02"})[0]
    assert subset["counts"]["valid_rows"] == 1
    assert subset["cache_selection"]["original_start_date"] == "2024-01-01"
    assert subset["sha256"] == manifests[0]["sha256"]
    assert len([url for url in calls if "/griddap/" in url]) == 1
    Path(manifests[0]["local_path"]).write_bytes(b"corrupt cache")
    ocean_data.fetch_noaa(**kwargs)
    assert len([url for url in calls if "/griddap/" in url]) == 2


def test_missing_dates_use_mirror_values_and_padding_is_excluded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Synthetic provider fixtures exercise merging, not the live NOAA service.
    lines = SYNTHETIC_CSV.splitlines(keepends=True)
    primary = b"".join(lines[:3]) + lines[3].replace(b"2024-01-02", b"2024-01-03")
    patch = b"".join(lines[:2] + lines[3:])
    requested: list[tuple[date, date]] = []

    def fake_mirror(first: date, last: date, *_: Any) -> tuple[bytes, list[dict[str, Any]]]:
        requested.append((first, last))
        return patch, [{"fixture": "synthetic mirror"}]

    monkeypatch.setattr(ocean_data, "_psl_gap_csv", fake_mirror)
    merged, artifacts, repaired, counts = ocean_data._complete_dates(
        primary,
        first=date(2024, 1, 1),
        last=date(2024, 1, 2),
        box=BOX,
        snapped=(120.125, 124.875, 25.125, 29.875),
        stride=8,
        directory=tmp_path,
        filename="synthetic.csv",
    )
    rows, _ = ocean_data.parse_noaa_csv(merged, start=date(2024, 1, 1), end=date(2024, 1, 2), bounds=BOX)
    assert requested == [(date(2024, 1, 2), date(2024, 1, 2))]
    assert repaired == ["2024-01-02"] and counts["outside_time_rows"] == 1
    assert len(rows) == 2 and rows[-1].sst == 21.0
    assert (tmp_path / "synthetic.erddap.csv").read_bytes() == primary
    assert artifacts[0]["sha256"] == hashlib.sha256(primary).hexdigest()


def synthetic_series(n: int = 300) -> tuple[list[date], np.ndarray]:
    days = [date(2023, 1, 1) + timedelta(days=index) for index in range(n)]
    values = 20 + 5 * np.sin(np.arange(n) * 2 * np.pi / 365.2425) + 0.1 * np.cos(np.arange(n) * 0.7)
    return days, values


def test_features_and_training_labels_cannot_see_future() -> None:
    days, values = synthetic_series()
    altered = values.copy()
    altered[181:] = 999
    np.testing.assert_array_equal(
        forecasting.features_at(values, days, 180, 3), forecasting.features_at(altered, days, 180, 3)
    )
    x1, y1, latest = forecasting.training_matrix(values, days, origin=180, horizon=3)
    x2, y2, _ = forecasting.training_matrix(altered, days, origin=180, horizon=3)
    assert latest == 180
    np.testing.assert_array_equal(x1, x2)
    np.testing.assert_array_equal(y1, y2)
    prepared = forecasting.prepare_horizon(values, days, 3)
    altered_prepared = forecasting.prepare_horizon(altered, days, 3)
    fast_x, fast_y = prepared.training_prefix(180)
    altered_x, altered_y = altered_prepared.training_prefix(180)
    np.testing.assert_array_equal(fast_x, x1)
    np.testing.assert_array_equal(fast_y, y1)
    np.testing.assert_array_equal(fast_x, altered_x)
    np.testing.assert_array_equal(fast_y, altered_y)


def test_gap_is_never_interpolated_or_used_as_daily_lag() -> None:
    days, values = synthetic_series()
    gapped_days = days[:100] + days[101:]
    gapped_values = np.concatenate((values[:100], values[101:]))
    tail_days, tail = forecasting.contiguous_tail(gapped_days, gapped_values)
    assert tail_days[0] == days[101] and len(tail) == 199
    with pytest.raises(ValueError, match="至少需要"):
        forecasting.backtest_and_predict(gapped_days, gapped_values, horizon=1)


def test_actual_estimator_constant_fixture_selects_persistence_and_calibrates() -> None:
    days, _ = synthetic_series(270)
    metrics, predictions, parameters = forecasting.backtest_and_predict(days, [20.0] * 270, horizon=1)
    h1 = metrics["per_horizon"]["1"]
    assert parameters["selected_models_by_horizon"] == ["persistence"]
    assert h1["test"]["selected"]["mae"] == 0
    assert h1["test_interval_coverage"] == 1
    assert h1["test_origin_count"] >= 7
    assert predictions[0]["target_date"] == (days[-1] + timedelta(days=1)).isoformat()
    assert predictions[0]["predicted_sst"] == 20.0


def test_model_selection_and_interval_width_do_not_use_test_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    days, values = synthetic_series(300)

    def controlled(
        values: np.ndarray,
        days: list[date],
        *,
        horizon: int,
        first_origin: int,
        last_target_exclusive: int,
        **_: Any,
    ) -> list[forecasting.OriginPrediction]:
        # Synthetic validation favours persistence, synthetic test favours candidate.
        validation = last_target_exclusive == 240
        return [
            forecasting.OriginPrediction(
                first_origin + index,
                first_origin + index + horizon,
                first_origin + index,
                20.0,
                20.1 if validation else 25.0,
                21.0 if validation else 20.0,
            )
            for index in range(12)
        ]

    monkeypatch.setattr(forecasting, "rolling_predictions", controlled)
    metrics, _, _ = forecasting.backtest_and_predict(days, values, horizon=1)
    result = metrics["per_horizon"]["1"]
    assert result["selected_model"] == "persistence"
    assert result["interval_half_width"] == 0.1
    assert result["test_interval_coverage"] == 0
    assert result["test_mae_skill_vs_persistence"] == 0


@pytest.mark.parametrize(
    "operation,value,threshold,expected",
    [
        (">", 2, 2, False),
        (">=", 2, 2, True),
        ("<", -3, -2, True),
        ("<=", -2, -2, True),
        (">", None, 2, False),
    ],
)
def test_alert_rule_boundaries(operation: str, value: float | None, threshold: float, expected: bool) -> None:
    assert rule_matches(value, operator_name=operation, threshold=threshold) is expected


def fixture_manifest(tmp_path: Path, content: bytes = SYNTHETIC_CSV) -> dict[str, Any]:
    path = tmp_path / "explicitly_synthetic_test_fixture.csv"
    path.write_bytes(content)
    _, counts = ocean_data.parse_noaa_csv(content, start=date(2024, 1, 1), end=date(2024, 1, 2), bounds=BOX)
    return {
        "local_path": str(path),
        "sha256": hashlib.sha256(content).hexdigest(),
        "start_date": "2024-01-01",
        "end_date": "2024-01-02",
        "counts": counts,
        "fixture": "synthetic, dedicated test database only",
    }


@pytest.mark.integration
def test_postgres_import_is_idempotent_and_preserves_provenance(
    db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [fixture_manifest(tmp_path)])
    first = ocean_data.import_noaa(db_session, start_date="2024-01-01", end_date="2024-01-02", bounds=BOX)
    second = ocean_data.import_noaa(db_session, start_date="2024-01-01", end_date="2024-01-02", bounds=BOX)
    assert first["records_imported"] == 2
    assert second["records_imported"] == 0 and second["records_skipped"] == 2
    rows = db_session.scalars(select(Observation)).all()
    assert len(rows) == 2 and all(row.import_run_id == first["id"] for row in rows)
    assert db_session.scalar(select(func.count()).select_from(MonitoringPoint)) == 1


@pytest.mark.integration
def test_postgres_partial_import_rolls_back_and_failure_is_recorded(
    db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    good = fixture_manifest(tmp_path)
    bad = {**good, "sha256": "0" * 64}
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [good, bad])
    with pytest.raises(ValueError, match="校验和"):
        ocean_data.import_noaa(db_session, start_date="2024-01-01", end_date="2024-01-02", bounds=BOX)
    assert db_session.scalar(select(func.count()).select_from(Observation)) == 0
    assert db_session.scalar(select(func.count()).select_from(MonitoringPoint)) == 0
    run = db_session.scalars(select(ImportRun)).one()
    assert run.status == "failed" and "校验和" in run.error_message


@pytest.mark.integration
def test_postgres_alert_dedup_keeps_ack_and_uses_latest_day(
    db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [fixture_manifest(tmp_path)])
    ocean_data.import_noaa(db_session, start_date="2024-01-01", end_date="2024-01-02", bounds=BOX)
    db_session.execute(update(AlertRule).values(is_active=False))
    rule = AlertRule(
        name="Synthetic fixture threshold", metric="anomaly", operator=">=", threshold=2, severity="warning"
    )
    db_session.add(rule)
    db_session.commit()
    assert evaluate_alerts(db_session) == {"created": 1, "evaluated": 1}
    alert = db_session.scalars(select(Alert)).one()
    assert alert.observed_on == date(2024, 1, 2)
    alert.status, alert.acknowledged_at = "acknowledged", datetime.now(UTC)
    db_session.commit()
    assert evaluate_alerts(db_session)["created"] == 0
    db_session.refresh(alert)
    assert alert.status == "acknowledged" and alert.acknowledged_at is not None


@pytest.mark.integration
def test_postgres_insufficient_forecast_records_failed_run(
    db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [fixture_manifest(tmp_path)])
    ocean_data.import_noaa(db_session, start_date="2024-01-01", end_date="2024-01-02", bounds=BOX)
    point_id = db_session.scalar(select(MonitoringPoint.id))
    with pytest.raises(ValueError, match="至少需要"):
        forecasting.run_forecast(db_session, point_id=point_id)
    assert db_session.scalars(select(ForecastRun)).one().status == "failed"
    assert db_session.scalar(select(func.count()).select_from(Forecast)) == 0


@pytest.mark.integration
def test_postgres_forecast_persists_real_computation_for_synthetic_fixture(
    db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ocean_data, "fetch_noaa", lambda **_: [fixture_manifest(tmp_path)])
    ocean_data.import_noaa(db_session, start_date="2024-01-01", end_date="2024-01-02", bounds=BOX)
    first = db_session.scalars(select(Observation).order_by(Observation.observed_on)).first()
    assert first is not None
    # Additional constant values remain test-only and are rolled back by the fixture.
    for offset in range(2, 270):
        db_session.add(
            Observation(
                point_id=first.point_id,
                source_id=first.source_id,
                observed_on=date(2024, 1, 1) + timedelta(days=offset),
                sst=21.0,
                quality_flag="explicit_synthetic_test_fixture",
            )
        )
    db_session.commit()
    job, pending_run, _ = job_manager.create_forecast_job(db_session, point_id=first.point_id, horizon=1)
    db_session.commit()
    claimed = job_manager.claim_job(db_session, worker_id="synthetic-forecast-worker")
    assert claimed is not None and claimed.id == job.id
    result = forecasting.run_forecast(
        db_session,
        point_id=first.point_id,
        horizon=1,
        run_id=pending_run.id,
    )
    assert job_manager.finish_job(
        db_session,
        job_id=job.id,
        worker_id="synthetic-forecast-worker",
    )
    stored_run = db_session.get(ForecastRun, result["run_id"])
    forecast = db_session.scalars(select(Forecast)).one()
    assert stored_run is not None and stored_run.status == "completed"
    assert stored_run.job_id == job.id
    assert stored_run.metrics["per_horizon"]["1"]["test"]["selected"]["n"] >= 7
    assert forecast.target_date == stored_run.trained_until + timedelta(days=1)
    assert forecast.point_id == stored_run.point_id and forecast.predicted_sst == 21.0
