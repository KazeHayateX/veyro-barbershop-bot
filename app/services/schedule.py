from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Appointment, Break, Business, Service, Staff, TimeOff, WorkingHours
from app.domain.enums import AppointmentStatus
from app.domain.slots import BusyInterval, TimeRange, generate_slots
from app.services.catalog import get_staff, list_staff_for_service


@dataclass(frozen=True)
class AvailableSlot:
    staff: Staff
    start_at: datetime


async def get_available_slots(
    session: AsyncSession,
    business: Business,
    service: Service,
    *,
    day: date,
    staff_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> list[AvailableSlot]:
    tz = ZoneInfo(business.timezone)
    day_start = datetime.combine(day, time.min, tzinfo=tz)
    day_end = day_start + timedelta(days=1)
    day_start_utc = day_start.astimezone(UTC)
    day_end_utc = day_end.astimezone(UTC)
    now = now or datetime.now(UTC)

    if staff_id is not None:
        staff_members = [await get_staff(session, staff_id)]
        if not staff_members[0].is_active:
            return []
    else:
        staff_members = await list_staff_for_service(
            session,
            business.id,
            service.id,
            active_only=True,
        )

    if not staff_members:
        return []

    staff_ids = [item.id for item in staff_members]

    working_result = await session.execute(
        select(WorkingHours).where(
            WorkingHours.staff_id.in_(staff_ids),
            WorkingHours.weekday == day.weekday(),
        )
    )
    working_by_staff: dict[uuid.UUID, list[TimeRange]] = {item_id: [] for item_id in staff_ids}
    for item in working_result.scalars():
        working_by_staff[item.staff_id].append(TimeRange(item.start_time, item.end_time))

    breaks_result = await session.execute(
        select(Break).where(
            Break.staff_id.in_(staff_ids),
            Break.weekday == day.weekday(),
        )
    )
    breaks_by_staff: dict[uuid.UUID, list[TimeRange]] = {item_id: [] for item_id in staff_ids}
    for item in breaks_result.scalars():
        breaks_by_staff[item.staff_id].append(TimeRange(item.start_time, item.end_time))

    time_off_result = await session.execute(
        select(TimeOff).where(
            TimeOff.staff_id.in_(staff_ids),
            TimeOff.start_at < day_end_utc,
            TimeOff.end_at > day_start_utc,
        )
    )
    busy_by_staff: dict[uuid.UUID, list[BusyInterval]] = {item_id: [] for item_id in staff_ids}
    for item in time_off_result.scalars():
        busy_by_staff[item.staff_id].append(BusyInterval(item.start_at, item.end_at))

    appointments_result = await session.execute(
        select(Appointment).where(
            Appointment.staff_id.in_(staff_ids),
            Appointment.status == AppointmentStatus.CONFIRMED.value,
            Appointment.start_at < day_end_utc,
            Appointment.end_at > day_start_utc,
        )
    )
    for item in appointments_result.scalars():
        busy_by_staff[item.staff_id].append(
            BusyInterval(
                item.start_at,
                item.end_at + timedelta(minutes=business.buffer_min),
            )
        )

    result: list[AvailableSlot] = []
    for staff in staff_members:
        slots = generate_slots(
            day=day,
            tz=tz,
            working_hours=working_by_staff[staff.id],
            breaks=breaks_by_staff[staff.id],
            busy=busy_by_staff[staff.id],
            service_duration_min=service.duration_min,
            buffer_min=business.buffer_min,
            slot_step_min=business.slot_step_min,
            now=now,
            lead_time_min=business.lead_time_min,
        )
        result.extend(AvailableSlot(staff=staff, start_at=slot) for slot in slots)

    result.sort(key=lambda item: (item.start_at, item.staff.sort_order, item.staff.name))
    return result
