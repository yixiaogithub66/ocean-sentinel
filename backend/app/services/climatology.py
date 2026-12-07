"""Strict validation for the future daily climatology import."""

from __future__ import annotations

import csv
import hashlib
import io
from collections.abc import Iterable
from typing import Any

REQUIRED_COLUMNS = {
    "point_id",
    "day_of_year",
    "mean_sst",
    "p90_sst",
    "baseline_years",
}


def validate_climatology_csv(
    payload: bytes,
    *,
    expected_point_ids: set[int],
    expected_sha256: str | None = None,
    expected_days: int = 366,
) -> dict[str, Any]:
    """Validate the whole file before a caller creates any climatology rows."""
    actual_sha = hashlib.sha256(payload).hexdigest()
    if expected_sha256 is not None and actual_sha.lower() != expected_sha256.lower():
        raise ValueError("气候态文件 SHA-256 与声明不一致")
    if not expected_point_ids:
        raise ValueError("气候态校验需要非空的点位集合")
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("气候态文件必须为 UTF-8 CSV") from exc
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or not REQUIRED_COLUMNS.issubset(reader.fieldnames):
        raise ValueError(
            "气候态 CSV 必须包含 point_id/day_of_year/mean_sst/p90_sst/baseline_years"
        )
    expected_days_set = set(range(1, expected_days + 1))
    seen: set[tuple[int, int]] = set()
    days_by_point: dict[int, set[int]] = {}
    baseline_years: list[int] = []
    rows = 0
    for line_number, raw in enumerate(reader, start=2):
        rows += 1
        try:
            point_id = int(raw["point_id"])
            day_of_year = int(raw["day_of_year"])
            mean_sst = float(raw["mean_sst"])
            p90_sst = float(raw["p90_sst"])
            years = int(raw["baseline_years"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"气候态第 {line_number} 行格式无效") from exc
        if point_id not in expected_point_ids:
            raise ValueError(f"气候态第 {line_number} 行 point_id 不在目标网格中")
        if not 1 <= day_of_year <= expected_days:
            raise ValueError(f"气候态第 {line_number} 行 day_of_year 越界")
        if not (-5 <= mean_sst <= 45 and -5 <= p90_sst <= 45):
            raise ValueError(f"气候态第 {line_number} 行温度超出合理范围")
        if p90_sst < mean_sst:
            raise ValueError(f"气候态第 {line_number} 行 p90 小于均值")
        if years < 1 or years > 100:
            raise ValueError(f"气候态第 {line_number} 行 baseline_years 不合理")
        key = (point_id, day_of_year)
        if key in seen:
            raise ValueError("气候态文件含重复的 point_id/day_of_year")
        seen.add(key)
        days_by_point.setdefault(point_id, set()).add(day_of_year)
        baseline_years.append(years)
    expected_rows = len(expected_point_ids) * expected_days
    if rows != expected_rows:
        raise ValueError(
            f"气候态行数不完整：{rows}，应为 {expected_rows}"
        )
    expected_ids = set(expected_point_ids)
    if set(days_by_point) != expected_ids:
        raise ValueError("气候态文件的 point_id 未完整覆盖目标网格")
    for point_id, days in days_by_point.items():
        if days != expected_days_set:
            raise ValueError(f"点位 {point_id} 的 day_of_year 不完整")
    standard = all(years >= 30 for years in baseline_years)
    return {
        "sha256": actual_sha,
        "rows": rows,
        "point_count": len(days_by_point),
        "days_per_point": expected_days,
        "is_standard_30y": standard,
        "min_baseline_years": min(baseline_years),
        "max_baseline_years": max(baseline_years),
    }


def expected_full_grid_rows(point_ids: Iterable[int], *, days: int = 366) -> int:
    return len(set(point_ids)) * days
