from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Appointment, Reminder
from app.domain.enums import AppointmentStatus, ReminderKind, ReminderStatus


async def schedule_reminders(
    session: AsyncSession,
    appointment: Appointment,
    *,
    now: datetime | None = None,
) -> None:
    now = now or datetime.now(UTC)
    if appointment.status != AppointmentStatus.CONFIRMED.value:
        await cancel_pending_reminders(session, appointment.id)
        return

    existing_result = await session.execute(
        select(Reminder).where(Reminder.appointment_id == appointment.id)
    )
    existing = {item.kind: item for item in existing_result.scalars()}

    for kind, delta in (
        (ReminderKind.H24, timedelta(hours=24)),
        (ReminderKind.H2, timedelta(hours=2)),
    ):
        send_at = appointment.start_at - delta
        reminder = existing.get(kind.value)
        if send_at <= now:
            # The new time is too close for this reminder. Cancel a stale
            # pending reminder left over from the previous time.
            if reminder is not None and reminder.status == ReminderStatus.PENDING.value:
                reminder.status = ReminderStatus.CANCELLED.value
            continue
        if reminder is None:
            session.add(
                Reminder(
                    appointment_id=appointment.id,
                    kind=kind.value,
                    send_at=send_at,
                    status=ReminderStatus.PENDING.value,
                )
            )
        else:
            reminder.send_at = send_at
            reminder.status = ReminderStatus.PENDING.value
            reminder.sent_at = None
            reminder.attempts = 0
            reminder.last_error = None


async def cancel_pending_reminders(
    session: AsyncSession,
    appointment_id,
) -> None:
    result = await session.execute(
        select(Reminder).where(
            Reminder.appointment_id == appointment_id,
            Reminder.status == ReminderStatus.PENDING.value,
        )
    )
    for reminder in result.scalars():
        reminder.status = ReminderStatus.CANCELLED.value
