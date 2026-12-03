from datetime import UTC, datetime

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.config import get_settings
from app.db.models import Appointment, Reminder
from app.db.session import SessionLocal
from app.domain.enums import AppointmentStatus, ReminderKind, ReminderStatus
from app.logging import logger
from app.utils.datetime import format_appointment_datetime


def _reminder_text(reminder: Reminder, appointment: Appointment) -> str:
    when = format_appointment_datetime(appointment.start_at, appointment.business.timezone)
    if reminder.kind == ReminderKind.H24.value:
        return (
            "Напоминаем: завтра в "
            f"<b>{when}</b> у вас <b>{appointment.service.name}</b> "
            f"у мастера <b>{appointment.staff.name}</b>.\n\n"
            "Если планы изменились, запись можно перенести или отменить."
        )
    return (
        f"Ваша запись через 2 часа: <b>{when}</b>, "
        f"<b>{appointment.service.name}</b>, мастер <b>{appointment.staff.name}</b>."
    )


async def send_due_reminders(ctx) -> int:
    settings = get_settings()
    if not settings.bot_token_configured:
        logger.warning("BOT_TOKEN is not configured; reminder sending is skipped")
        return 0

    session = (
        AiohttpSession(proxy=settings.bot_proxy_url)
        if settings.bot_proxy_url
        else None
    )
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        session=session,
    )
    now = datetime.now(UTC)
    sent_count = 0
    try:
        async with SessionLocal() as session:
            result = await session.execute(
                select(Reminder)
                .where(
                    Reminder.status == ReminderStatus.PENDING.value,
                    Reminder.send_at <= now,
                )
                .options(
                    joinedload(Reminder.appointment).joinedload(Appointment.client),
                    joinedload(Reminder.appointment).joinedload(Appointment.service),
                    joinedload(Reminder.appointment).joinedload(Appointment.staff),
                    joinedload(Reminder.appointment).joinedload(Appointment.business),
                )
                .order_by(Reminder.send_at)
                .limit(100)
            )
            reminders = list(result.scalars().unique())

            for reminder in reminders:
                appointment = reminder.appointment
                if appointment.status != AppointmentStatus.CONFIRMED.value:
                    reminder.status = ReminderStatus.CANCELLED.value
                    continue
                if not appointment.client.telegram_id:
                    reminder.status = ReminderStatus.FAILED.value
                    reminder.last_error = "Client has no telegram_id"
                    continue

                reminder.attempts += 1
                try:
                    await bot.send_message(
                        appointment.client.telegram_id,
                        _reminder_text(reminder, appointment),
                    )
                except Exception as exc:  # noqa: BLE001
                    reminder.last_error = f"{exc.__class__.__name__}: {exc}"
                    if reminder.attempts >= 3:
                        reminder.status = ReminderStatus.FAILED.value
                    logger.warning(
                        "Reminder {} failed: {}", reminder.id, reminder.last_error
                    )
                else:
                    reminder.status = ReminderStatus.SENT.value
                    reminder.sent_at = now
                    sent_count += 1

            await session.commit()
            logger.info("Processed {} due reminders, sent {}", len(reminders), sent_count)
    finally:
        await bot.session.close()
    return sent_count
