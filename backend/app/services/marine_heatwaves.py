"""Pure Hobday-style marine heatwave event detection.

The caller supplies one daily sea-surface-temperature series for a single
grid cell and a daily climatology.  This module performs no I/O, database
access, interpolation, or fallback threshold substitution.

Detection conventions:

* An exceedance day has ``sst > p90_sst``.  Equality is not an exceedance.
* An event requires at least five exceedance days.  Consecutive exceedance
  runs are joined when separated by at most two non-exceedance days.  A gap
  of three or more days starts a separate candidate event.
* The event starts on the first exceedance day and ends on the last
  exceedance day.  ``event_days`` contains every calendar day in that closed
  interval, including bridge days, and ``duration_days`` is its length.
* Mean, maximum, and cumulative intensity use ``sst - mean_sst`` on every day
  in the event interval, including bridge days.  They are not computed
  against ``p90_sst``.  When peak intensity is tied, ``peak_date`` is the
  earliest tied day.
* Month/day keys ``(month, day)`` take precedence.  Integer day-of-year keys
  are accepted as a secondary representation.  February 29 therefore uses
  either ``(2, 29)`` or the leap year's day-of-year key; there is no
  interpolation or fallback to an adjacent calendar date.

Climatology coverage is required for every observation date in the supplied
window.  An empty mapping returns ``UNAVAILABLE``; missing or invalid entries
return ``DEGRADED``.  Both fail closed with no events.  This function does not
verify the provenance or length of the climatology baseline, so a database or
API integration must establish that separately before calling the result a
canonical marine heatwave.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

MIN_EXCEEDANCE_DAYS = 5
MAX_BRIDGE_DAYS = 2

type ClimatologyKey = tuple[int, int] | int
type SSTObservation = tuple[date, float]

_MISSING = object()


@dataclass(frozen=True, slots=True)
class DailyClimatology:
    """Synthetic or externally supplied daily mean and 90th-percentile SST."""

    mean_sst: float
    p90_sst: float


@dataclass(frozen=True, slots=True)
class MarineHeatwaveEvent:
    """One detected event, including bridged calendar days."""

    event_days: tuple[date, ...]
    duration_days: int
    mean_intensity: float
    max_intensity: float
    cumulative_intensity: float
    peak_date: date

    @property
    def start_date(self) -> date:
        """First exceedance day in the event interval."""
        return self.event_days[0]

    @property
    def end_date(self) -> date:
        """Last exceedance day in the event interval."""
        return self.event_days[-1]


class DetectionStatus(StrEnum):
    """Whether the supplied climatology was sufficient for detection."""

    COMPLETE = "complete"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class MarineHeatwaveResult:
    """Detection result with an explicit fail-closed status."""

    status: DetectionStatus
    events: tuple[MarineHeatwaveEvent, ...] = ()
    reason: str | None = None
    missing_climatology_dates: tuple[date, ...] = ()
    invalid_climatology_dates: tuple[date, ...] = ()


def _normalize_observations(
    observations: Iterable[SSTObservation],
) -> tuple[SSTObservation, ...]:
    normalized: list[SSTObservation] = []
    previous_day: date | None = None
    for index, item in enumerate(observations, start=1):
        try:
            day, raw_sst = item
        except (TypeError, ValueError) as exc:
            raise ValueError(f"第 {index} 条观测必须为 (date, sst)") from exc
        if isinstance(day, datetime) or not isinstance(day, date):
            raise ValueError(f"第 {index} 条观测日期必须为 date")
        if isinstance(raw_sst, bool):
            raise ValueError(f"第 {index} 条观测海温不得为布尔值")
        try:
            sst = float(raw_sst)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"第 {index} 条观测海温不是数值") from exc
        if not math.isfinite(sst):
            raise ValueError(f"第 {index} 条观测海温必须为有限值")
        if previous_day is not None:
            difference = (day - previous_day).days
            if difference == 0:
                raise ValueError(f"观测日期重复：{day.isoformat()}")
            if difference < 0:
                raise ValueError("观测日期必须严格递增")
            if difference != 1:
                raise ValueError("观测必须逐日连续；缺日不得静默插值或跳过后继续检测")
        normalized.append((day, sst))
        previous_day = day
    return tuple(normalized)


def _entry_for(day: date, climatology: Mapping[ClimatologyKey, DailyClimatology]):
    entry = climatology.get((day.month, day.day), _MISSING)
    if entry is _MISSING:
        entry = climatology.get(day.timetuple().tm_yday, _MISSING)
    return entry


def _validated_entry(entry: object) -> DailyClimatology | None:
    if not isinstance(entry, DailyClimatology):
        return None
    if isinstance(entry.mean_sst, bool) or isinstance(entry.p90_sst, bool):
        return None
    try:
        mean_sst = float(entry.mean_sst)
        p90_sst = float(entry.p90_sst)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(mean_sst) or not math.isfinite(p90_sst):
        return None
    if p90_sst < mean_sst:
        return None
    return DailyClimatology(mean_sst=mean_sst, p90_sst=p90_sst)


def _resolve_climatology(
    observations: tuple[SSTObservation, ...],
    climatology: Mapping[ClimatologyKey, DailyClimatology],
) -> tuple[
    tuple[DailyClimatology, ...],
    tuple[date, ...],
    tuple[date, ...],
]:
    resolved: list[DailyClimatology] = []
    missing: list[date] = []
    invalid: list[date] = []
    for day, _ in observations:
        entry = _entry_for(day, climatology)
        if entry is _MISSING:
            missing.append(day)
            continue
        validated = _validated_entry(entry)
        if validated is None:
            invalid.append(day)
            continue
        resolved.append(validated)
    return tuple(resolved), tuple(missing), tuple(invalid)


def _make_event(
    observations: tuple[SSTObservation, ...],
    climatology: tuple[DailyClimatology, ...],
    start_index: int,
    end_index: int,
) -> MarineHeatwaveEvent:
    event_days = tuple(day for day, _ in observations[start_index : end_index + 1])
    intensities = tuple(
        sst - climatology[index].mean_sst
        for index, (_, sst) in enumerate(
            observations[start_index : end_index + 1],
            start=start_index,
        )
    )
    peak_index = max(
        range(len(intensities)),
        key=intensities.__getitem__,
    )
    return MarineHeatwaveEvent(
        event_days=event_days,
        duration_days=len(event_days),
        mean_intensity=math.fsum(intensities) / len(intensities),
        max_intensity=max(intensities),
        cumulative_intensity=math.fsum(intensities),
        peak_date=event_days[peak_index],
    )


def _detect_complete_events(
    observations: tuple[SSTObservation, ...],
    climatology: tuple[DailyClimatology, ...],
) -> tuple[MarineHeatwaveEvent, ...]:
    events: list[MarineHeatwaveEvent] = []
    event_start: int | None = None
    last_exceedance: int | None = None
    exceedance_count = 0

    for index, ((_, sst), daily) in enumerate(zip(observations, climatology, strict=True)):
        if sst <= daily.p90_sst:
            continue
        if event_start is None:
            event_start = index
            exceedance_count = 0
        elif last_exceedance is not None and index - last_exceedance - 1 > MAX_BRIDGE_DAYS:
            if exceedance_count >= MIN_EXCEEDANCE_DAYS:
                events.append(
                    _make_event(
                        observations,
                        climatology,
                        event_start,
                        last_exceedance,
                    )
                )
            event_start = index
            exceedance_count = 0
        exceedance_count += 1
        last_exceedance = index

    if event_start is not None and last_exceedance is not None and exceedance_count >= MIN_EXCEEDANCE_DAYS:
        events.append(
            _make_event(
                observations,
                climatology,
                event_start,
                last_exceedance,
            )
        )
    return tuple(events)


def detect_marine_heatwaves(
    observations: Iterable[SSTObservation],
    climatology: Mapping[ClimatologyKey, DailyClimatology],
) -> MarineHeatwaveResult:
    """Detect Hobday-style events for one grid cell.

    Observations must be strictly increasing, one calendar day apart, with no
    duplicate, reverse, or missing dates.  Every observation date needs a
    finite climatology entry with ``p90_sst >= mean_sst``.  Month/day keys are
    preferred over integer day-of-year keys, and no adjacent-day
    interpolation is performed.

    The supplied window is evaluated in full.  Candidate events are flushed
    at the final observation, so an event ending on the last day is retained.
    See the module docstring for event and intensity conventions.
    """
    normalized = _normalize_observations(observations)
    if not normalized:
        return MarineHeatwaveResult(
            status=DetectionStatus.UNAVAILABLE,
            reason="没有可评估的逐日海温观测",
        )
    if not climatology:
        return MarineHeatwaveResult(
            status=DetectionStatus.UNAVAILABLE,
            reason="没有逐日气候态，未进行海洋热浪检测",
            missing_climatology_dates=tuple(day for day, _ in normalized),
        )

    resolved, missing, invalid = _resolve_climatology(normalized, climatology)
    if missing or invalid:
        details: list[str] = []
        if missing:
            details.append(f"缺少 {len(missing)} 日气候态")
        if invalid:
            details.append(f"{len(invalid)} 日气候态无效")
        return MarineHeatwaveResult(
            status=DetectionStatus.DEGRADED,
            reason="；".join(details) + "，已拒绝生成事件",
            missing_climatology_dates=missing,
            invalid_climatology_dates=invalid,
        )

    return MarineHeatwaveResult(
        status=DetectionStatus.COMPLETE,
        events=_detect_complete_events(normalized, resolved),
    )
