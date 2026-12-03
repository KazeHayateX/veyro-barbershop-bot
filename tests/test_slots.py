from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from app.domain.slots import BusyInterval, TimeRange, generate_slots

TZ = ZoneInfo("Europe/Moscow")
DAY = date(2026, 12, 7)  # Monday


def _now_before_day() -> datetime:
    return datetime(2026, 12, 6, 12, 0, tzinfo=TZ).astimezone(UTC)


def test_generates_slots_with_lunch_break() -> None:
    slots = generate_slots(
        day=DAY,
        tz=TZ,
        working_hours=[TimeRange(time(10, 0), time(20, 0))],
        breaks=[TimeRange(time(14, 0), time(15, 0))],
        service_duration_min=60,
        buffer_min=15,
        slot_step_min=30,
        now=_now_before_day(),
    )
    local_times = [slot.strftime("%H:%M") for slot in slots]
    assert local_times[:6] == ["10:00", "10:30", "11:00", "11:30", "12:00", "12:30"]
    assert "13:00" not in local_times
    assert "13:30" not in local_times
    assert local_times[-1] == "18:30"
    assert len(slots) == 14


def test_existing_appointment_blocks_slot_and_buffer() -> None:
    busy = [
        BusyInterval(
            datetime(2026, 12, 7, 11, 0, tzinfo=TZ),
            datetime(2026, 12, 7, 12, 15, tzinfo=TZ),
        )
    ]
    slots = generate_slots(
        day=DAY,
        tz=TZ,
        working_hours=[TimeRange(time(10, 0), time(20, 0))],
        busy=busy,
        service_duration_min=60,
        buffer_min=15,
        slot_step_min=30,
        now=_now_before_day(),
    )
    local_times = [slot.strftime("%H:%M") for slot in slots]
    assert "10:00" not in local_times
    assert "10:30" not in local_times
    assert "11:00" not in local_times
    assert "12:30" in local_times


def test_lead_time_filters_early_slots() -> None:
    now = datetime(2026, 12, 7, 12, 0, tzinfo=TZ).astimezone(UTC)
    slots = generate_slots(
        day=DAY,
        tz=TZ,
        working_hours=[TimeRange(time(10, 0), time(20, 0))],
        breaks=[TimeRange(time(14, 0), time(15, 0))],
        service_duration_min=60,
        buffer_min=15,
        slot_step_min=30,
        now=now,
        lead_time_min=120,
    )
    local_times = [slot.strftime("%H:%M") for slot in slots]
    assert local_times[0] == "15:00"
    assert "14:30" not in local_times


def test_slot_fits_before_working_day_end() -> None:
    slots = generate_slots(
        day=DAY,
        tz=TZ,
        working_hours=[TimeRange(time(10, 0), time(11, 0))],
        service_duration_min=60,
        buffer_min=15,
        slot_step_min=30,
        now=_now_before_day(),
    )
    assert slots == []
