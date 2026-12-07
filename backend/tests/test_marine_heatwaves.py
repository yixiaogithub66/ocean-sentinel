"""Synthetic fixtures for Hobday-style marine heatwave detection."""

from __future__ import annotations

import math
from datetime import date, timedelta

import pytest

from app.services.marine_heatwaves import (
    DailyClimatology,
    DetectionStatus,
    detect_marine_heatwaves,
)


def observations_from(
    start: date,
    values: list[float],
) -> list[tuple[date, float]]:
    return [(start + timedelta(days=index), value) for index, value in enumerate(values)]


def climatology_for(
    observations: list[tuple[date, float]],
    *,
    mean_sst: float = 20.0,
    p90_sst: float = 21.0,
) -> dict[tuple[int, int], DailyClimatology]:
    return {(day.month, day.day): DailyClimatology(mean_sst, p90_sst) for day, _ in observations}


def test_exactly_five_exceedance_days_is_an_event_with_mean_based_intensity() -> None:
    observations = observations_from(
        date(2024, 1, 1),
        [22.0, 23.0, 24.0, 25.0, 26.0, 20.5],
    )
    result = detect_marine_heatwaves(
        observations,
        climatology_for(observations),
    )

    assert result.status is DetectionStatus.COMPLETE
    assert len(result.events) == 1
    event = result.events[0]
    assert event.event_days == tuple(day for day, _ in observations[:5])
    assert event.start_date == date(2024, 1, 1)
    assert event.end_date == date(2024, 1, 5)
    assert event.duration_days == 5
    assert event.mean_intensity == pytest.approx(4.0)
    assert event.max_intensity == pytest.approx(6.0)
    assert event.cumulative_intensity == pytest.approx(20.0)
    assert event.peak_date == date(2024, 1, 5)


def test_four_exceedance_days_is_not_an_event() -> None:
    observations = observations_from(
        date(2024, 1, 1),
        [22.0, 23.0, 24.0, 25.0, 20.5],
    )
    result = detect_marine_heatwaves(
        observations,
        climatology_for(observations),
    )

    assert result.status is DetectionStatus.COMPLETE
    assert result.events == ()


@pytest.mark.parametrize("gap_days", [1, 2])
def test_one_and_two_day_gaps_bridge_and_are_included_in_calendar_metrics(
    gap_days: int,
) -> None:
    values = [22.0, 22.0, 22.0, *([20.5] * gap_days), 22.0, 22.0]
    observations = observations_from(date(2024, 1, 1), values)
    result = detect_marine_heatwaves(
        observations,
        climatology_for(observations),
    )

    assert result.status is DetectionStatus.COMPLETE
    assert len(result.events) == 1
    event = result.events[0]
    assert event.duration_days == 5 + gap_days
    assert len(event.event_days) == 5 + gap_days
    assert event.event_days == tuple(day for day, _ in observations)
    assert event.mean_intensity == pytest.approx((10.0 + 0.5 * gap_days) / (5 + gap_days))
    assert event.max_intensity == pytest.approx(2.0)
    assert event.cumulative_intensity == pytest.approx(10.0 + 0.5 * gap_days)
    assert event.peak_date == date(2024, 1, 1)


def test_three_day_gap_splits_events_at_both_window_boundaries() -> None:
    values = [
        *([22.0] * 5),
        *([20.0] * 3),
        *([23.0] * 5),
    ]
    observations = observations_from(date(2024, 1, 1), values)
    result = detect_marine_heatwaves(
        observations,
        climatology_for(observations),
    )

    assert result.status is DetectionStatus.COMPLETE
    assert len(result.events) == 2
    first, second = result.events
    assert first.start_date == date(2024, 1, 1)
    assert first.end_date == date(2024, 1, 5)
    assert first.duration_days == 5
    assert first.mean_intensity == pytest.approx(2.0)
    assert second.start_date == date(2024, 1, 9)
    assert second.end_date == date(2024, 1, 13)
    assert second.duration_days == 5
    assert second.mean_intensity == pytest.approx(3.0)


def test_event_crosses_year_boundary_without_being_split() -> None:
    observations = observations_from(
        date(2023, 12, 29),
        [22.0] * 6,
    )
    result = detect_marine_heatwaves(
        observations,
        climatology_for(observations),
    )

    assert result.status is DetectionStatus.COMPLETE
    assert len(result.events) == 1
    event = result.events[0]
    assert event.start_date == date(2023, 12, 29)
    assert event.end_date == date(2024, 1, 3)
    assert event.duration_days == 6
    assert event.event_days[2:4] == (date(2023, 12, 31), date(2024, 1, 1))


def test_leap_day_uses_exact_february_29_climatology_without_fallback() -> None:
    observations = observations_from(
        date(2024, 2, 28),
        [22.0] * 5,
    )
    climatology = climatology_for(observations)
    climatology[(2, 29)] = DailyClimatology(mean_sst=20.0, p90_sst=22.5)

    result = detect_marine_heatwaves(observations, climatology)

    assert result.status is DetectionStatus.COMPLETE
    assert result.events == ()


def test_day_of_year_climatology_supports_leap_day() -> None:
    observations = observations_from(
        date(2024, 2, 27),
        [22.0] * 5,
    )
    climatology = {day.timetuple().tm_yday: DailyClimatology(20.0, 21.0) for day, _ in observations}

    result = detect_marine_heatwaves(observations, climatology)

    assert result.status is DetectionStatus.COMPLETE
    assert len(result.events) == 1
    assert date(2024, 2, 29) in result.events[0].event_days


def test_missing_february_29_climatology_degrades_without_events() -> None:
    observations = observations_from(
        date(2024, 2, 27),
        [22.0] * 5,
    )
    climatology = climatology_for(observations)
    del climatology[(2, 29)]

    result = detect_marine_heatwaves(observations, climatology)

    assert result.status is DetectionStatus.DEGRADED
    assert result.events == ()
    assert result.missing_climatology_dates == (date(2024, 2, 29),)
    assert "拒绝生成事件" in (result.reason or "")


def test_empty_climatology_is_unavailable_and_never_labels_events() -> None:
    observations = observations_from(
        date(2024, 1, 1),
        [30.0] * 5,
    )

    result = detect_marine_heatwaves(observations, {})

    assert result.status is DetectionStatus.UNAVAILABLE
    assert result.events == ()
    assert result.missing_climatology_dates == tuple(day for day, _ in observations)


@pytest.mark.parametrize(
    "entry",
    [
        DailyClimatology(mean_sst=math.nan, p90_sst=21.0),
        DailyClimatology(mean_sst=20.0, p90_sst=math.inf),
        DailyClimatology(mean_sst=22.0, p90_sst=21.0),
    ],
)
def test_invalid_climatology_degrades_without_using_zero_threshold(
    entry: DailyClimatology,
) -> None:
    observations = observations_from(
        date(2024, 1, 1),
        [30.0] * 5,
    )
    climatology = climatology_for(observations)
    climatology[(1, 3)] = entry

    result = detect_marine_heatwaves(observations, climatology)

    assert result.status is DetectionStatus.DEGRADED
    assert result.events == ()
    assert result.invalid_climatology_dates == (date(2024, 1, 3),)


@pytest.mark.parametrize(
    ("observations", "message"),
    [
        (
            [
                (date(2024, 1, 1), 22.0),
                (date(2024, 1, 1), 23.0),
            ],
            "重复",
        ),
        (
            [
                (date(2024, 1, 2), 22.0),
                (date(2024, 1, 1), 23.0),
            ],
            "严格递增",
        ),
        (
            [
                (date(2024, 1, 1), 22.0),
                (date(2024, 1, 3), 23.0),
            ],
            "逐日连续",
        ),
        (
            [
                (date(2024, 1, 1), math.nan),
                (date(2024, 1, 2), 23.0),
            ],
            "有限值",
        ),
        (
            [
                (date(2024, 1, 1), 22.0),
                (date(2024, 1, 2), math.inf),
            ],
            "有限值",
        ),
    ],
)
def test_invalid_observation_sequences_are_rejected(
    observations: list[tuple[date, float]],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        detect_marine_heatwaves(observations, {})
