"""Climatology validator fixtures are synthetic and never written to a database."""

from __future__ import annotations

import hashlib

import pytest

from app.services.climatology import validate_climatology_csv


def make_csv(point_ids: list[int], days: int = 366, baseline_years: int = 30) -> bytes:
    lines = ["point_id,day_of_year,mean_sst,p90_sst,baseline_years"]
    for point_id in point_ids:
        for day in range(1, days + 1):
            lines.append(f"{point_id},{day},20.0,21.5,{baseline_years}")
    return ("\n".join(lines) + "\n").encode()


def test_full_climatology_shape_and_sha_are_validated() -> None:
    point_ids = list(range(1, 174))
    payload = make_csv(point_ids)
    result = validate_climatology_csv(
        payload,
        expected_point_ids=set(point_ids),
        expected_sha256=hashlib.sha256(payload).hexdigest(),
    )
    assert result["rows"] == 173 * 366 == 63318
    assert result["point_count"] == 173
    assert result["is_standard_30y"] is True


def test_short_baseline_is_flagged_and_invalid_p90_is_rejected() -> None:
    point_ids = [1]
    payload = make_csv(point_ids, days=3, baseline_years=20)
    result = validate_climatology_csv(
        payload, expected_point_ids={1}, expected_days=3
    )
    assert result["is_standard_30y"] is False
    lines = payload.decode().splitlines()
    lines[1] = "1,1,20.0,19.0,30"
    with pytest.raises(ValueError, match="p90"):
        validate_climatology_csv(
            ("\n".join(lines) + "\n").encode(),
            expected_point_ids={1},
            expected_days=3,
        )


def test_climatology_rejects_sha_mismatch() -> None:
    payload = make_csv([1], days=3)
    with pytest.raises(ValueError, match="SHA-256"):
        validate_climatology_csv(
            payload,
            expected_point_ids={1},
            expected_sha256="0" * 64,
            expected_days=3,
        )


def test_climatology_rejects_duplicate_day() -> None:
    lines = make_csv([1], days=3).decode().splitlines()
    lines.append("1,2,20.0,21.5,30")
    with pytest.raises(ValueError, match="重复"):
        validate_climatology_csv(
            ("\n".join(lines) + "\n").encode(),
            expected_point_ids={1},
            expected_days=3,
        )


def test_climatology_rejects_incomplete_grid() -> None:
    payload = make_csv([1], days=3)
    with pytest.raises(ValueError, match="行数不完整"):
        validate_climatology_csv(
            payload,
            expected_point_ids={1, 2},
            expected_days=3,
        )


def test_climatology_rejects_unknown_point() -> None:
    payload = make_csv([2], days=3)
    with pytest.raises(ValueError, match="point_id"):
        validate_climatology_csv(
            payload,
            expected_point_ids={1},
            expected_days=3,
        )
