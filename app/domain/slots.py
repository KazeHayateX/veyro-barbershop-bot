from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class TimeRange:
    start: time
    end: time


@dataclass(frozen=True)
class BusyInterval:
    start: datetime
    end: datetime


def _overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    return a_start < b_end and b_start < a_end


def generate_slots(
    *,
    day: date,
    tz: ZoneInfo,
    working_hours: Sequence[TimeRange],
    breaks: Sequence[TimeRange] = (),
    busy: Sequence[BusyInterval] = (),
    service_duration_min: int,
    buffer_min: int = 0,
    slot_step_min: int = 30,
    now: datetime,
    lead_time_min: int = 0,
) -> list[datetime]:
    """Return free slot start datetimes in the business timezone.

    A slot is free when the service plus buffer does not overlap with
    breaks, busy intervals, or the end of a working interval.
    """
    if service_duration_min <= 0:
        raise ValueError("service_duration_min must be positive")
    if slot_step_min <= 0:
        raise ValueError("slot_step_min must be positive")
    if buffer_min < 0:
        raise ValueError("buffer_min must be non-negative")
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    now_local = now.astimezone(tz)
    min_start = now_local + timedelta(minutes=lead_time_min)
    slot_delta = timedelta(minutes=slot_step_min)
    duration = timedelta(minutes=service_duration_min)
    buffer = timedelta(minutes=buffer_min)

    break_intervals: list[tuple[datetime, datetime]] = []
    for br in breaks:
        start = datetime.combine(day, br.start, tzinfo=tz)
        end = datetime.combine(day, br.end, tzinfo=tz)
        if end > start:
            break_intervals.append((start, end))

    result: list[datetime] = []
    for working in working_hours:
        range_start = datetime.combine(day, working.start, tzinfo=tz)
        range_end = datetime.combine(day, working.end, tzinfo=tz)
        if range_end <= range_start:
            continue

        candidate = range_start
        while candidate + duration + buffer <= range_end:
            blocked_start = candidate
            blocked_end = candidate + duration + buffer

            if candidate >= min_start:
                has_conflict = any(
                    _overlaps(blocked_start, blocked_end, br_start, br_end)
                    for br_start, br_end in break_intervals
                )
                if not has_conflict:
                    has_conflict = any(
                        _overlaps(blocked_start, blocked_end, item.start, item.end)
                        for item in busy
                    )
                if not has_conflict:
                    result.append(candidate)

            candidate += slot_delta

    return sorted(set(result))
