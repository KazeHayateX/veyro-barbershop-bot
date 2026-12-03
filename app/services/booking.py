from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import Appointment, Business, Client, Service, Staff, staff_services
from app.domain.enums import AppointmentSource, AppointmentStatus
from app.domain.exceptions import BookingRuleError, NotFoundError, SlotTakenError
from app.domain.rules import ensure_can_book, ensure_can_cancel
from app.services.reminders import cancel_pending_reminders, schedule_reminders
from app.utils.phone import normalize_phone


async def get_or_create_client(
    session: AsyncSession,
    *,
    telegram_id: int | None = None,
    first_name: str = "",
    last_name: str | None = None,
    username: str | None = None,
    phone: str | None = None,
) -> Client:
    if phone:
        phone = normalize_phone(phone)
    conditions = []
    if telegram_id is not None:
        conditions.append(Client.telegram_id == telegram_id)
    if phone:
        conditions.append(Client.phone == phone)

    client: Client | None = None
    if conditions:
        result = await session.execute(
            select(Client).where(or_(*conditions)).order_by(Client.created_at).limit(1)
        )
        client = result.scalar_one_or_none()

    if client is None:
        client = Client(
            telegram_id=telegram_id,
            first_name=first_name,
            last_name=last_name,
            username=username,
            phone=phone,
            consent_at=datetime.now(UTC) if phone else None,
        )
        session.add(client)
        await session.flush()
        return client

    if telegram_id is not None:
        client.telegram_id = telegram_id
    if first_name:
        client.first_name = first_name
    if last_name:
        client.last_name = last_name
    if username:
        client.username = username
    if phone:
        client.phone = phone
        client.consent_at = client.consent_at or datetime.now(UTC)
    await session.flush()
    return client


async def count_active_bookings(
    session: AsyncSession,
    client_id: uuid.UUID,
    *,
    now: datetime | None = None,
) -> int:
    now = now or datetime.now(UTC)
    result = await session.execute(
        select(func.count(Appointment.id)).where(
            Appointment.client_id == client_id,
            Appointment.status == AppointmentStatus.CONFIRMED.value,
            Appointment.start_at > now,
        )
    )
    return int(result.scalar_one())


async def _ensure_staff_can_provide_service(
    session: AsyncSession,
    staff_id: uuid.UUID,
    service_id: uuid.UUID,
) -> None:
    result = await session.execute(
        select(staff_services.c.staff_id).where(
            staff_services.c.staff_id == staff_id,
            staff_services.c.service_id == service_id,
        )
    )
    if result.scalar_one_or_none() is None:
        raise BookingRuleError("Этот мастер не оказывает выбранную услугу.")


async def _ensure_no_conflict(
    session: AsyncSession,
    *,
    staff_id: uuid.UUID,
    start_at: datetime,
    end_at: datetime,
    buffer_min: int,
    exclude_id: uuid.UUID | None = None,
) -> None:
    """Reject slots that overlap another booking or its buffer."""
    buffer = timedelta(minutes=buffer_min)
    conditions = [
        Appointment.staff_id == staff_id,
        Appointment.status == AppointmentStatus.CONFIRMED.value,
        Appointment.start_at < end_at + buffer,
        Appointment.end_at + buffer > start_at,
    ]
    if exclude_id is not None:
        conditions.append(Appointment.id != exclude_id)
    result = await session.execute(select(Appointment.id).where(*conditions).limit(1))
    if result.scalar_one_or_none() is not None:
        raise SlotTakenError(
            "Это время занято или не хватает буфера между записями. "
            "Выберите другой слот."
        )


async def create_appointment(
    session: AsyncSession,
    *,
    business: Business,
    service: Service,
    staff: Staff,
    client: Client,
    start_at: datetime,
    source: AppointmentSource = AppointmentSource.BOT,
    comment: str | None = None,
    now: datetime | None = None,
) -> Appointment:
    now = now or datetime.now(UTC)
    if not service.is_active:
        raise BookingRuleError("Услуга недоступна.")
    if not staff.is_active:
        raise BookingRuleError("Мастер недоступен.")
    await _ensure_staff_can_provide_service(session, staff.id, service.id)
    ensure_can_book(
        start_at,
        now,
        lead_time_min=business.lead_time_min,
        horizon_days=business.booking_horizon_days,
    )

    active_count = await count_active_bookings(session, client.id, now=now)
    if active_count >= business.max_active_bookings:
        raise BookingRuleError(
            f"У клиента уже {active_count} активных записей. "
            f"Максимум — {business.max_active_bookings}."
        )

    end_at = start_at + timedelta(minutes=service.duration_min)
    await _ensure_no_conflict(
        session,
        staff_id=staff.id,
        start_at=start_at,
        end_at=end_at,
        buffer_min=business.buffer_min,
    )

    appointment = Appointment(
        business=business,
        staff=staff,
        service=service,
        client=client,
        start_at=start_at,
        end_at=end_at,
        status=AppointmentStatus.CONFIRMED.value,
        price_cents=service.price_cents,
        currency=service.currency,
        source=source.value,
        comment=comment,
    )
    session.add(appointment)
    try:
        await session.flush()
        await schedule_reminders(session, appointment, now=now)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise SlotTakenError("Это время уже занято. Выберите другой слот.") from exc

    return appointment


async def cancel_appointment(
    session: AsyncSession,
    appointment: Appointment,
    *,
    actor: str,
    reason: str | None = None,
    now: datetime | None = None,
    enforce_client_policy: bool = True,
) -> Appointment:
    now = now or datetime.now(UTC)
    if appointment.status != AppointmentStatus.CONFIRMED.value:
        raise BookingRuleError("Эту запись уже нельзя отменить.")

    if enforce_client_policy:
        result = await session.execute(
            select(Business).where(Business.id == appointment.business_id)
        )
        business = result.scalar_one()
        ensure_can_cancel(
            appointment.start_at,
            now,
            cancellation_hours=business.cancellation_hours,
        )

    if actor == "client":
        appointment.status = AppointmentStatus.CANCELLED_BY_CLIENT.value
    else:
        appointment.status = AppointmentStatus.CANCELLED_BY_ADMIN.value

    appointment.cancelled_at = now
    appointment.cancel_reason = reason
    await cancel_pending_reminders(session, appointment.id)
    await session.commit()
    return appointment


async def reschedule_appointment(
    session: AsyncSession,
    appointment: Appointment,
    *,
    new_start_at: datetime,
    actor: str,
    now: datetime | None = None,
    enforce_client_policy: bool = True,
) -> Appointment:
    now = now or datetime.now(UTC)
    if appointment.status != AppointmentStatus.CONFIRMED.value:
        raise BookingRuleError("Эту запись уже нельзя перенести.")

    business = await session.get(Business, appointment.business_id)
    service = await session.get(Service, appointment.service_id)
    if business is None or service is None:
        raise NotFoundError("Не найдены данные записи.")

    if enforce_client_policy:
        ensure_can_cancel(
            appointment.start_at,
            now,
            cancellation_hours=business.cancellation_hours,
        )
    ensure_can_book(
        new_start_at,
        now,
        lead_time_min=business.lead_time_min,
        horizon_days=business.booking_horizon_days,
    )

    new_end_at = new_start_at + timedelta(minutes=service.duration_min)
    await _ensure_no_conflict(
        session,
        staff_id=appointment.staff_id,
        start_at=new_start_at,
        end_at=new_end_at,
        buffer_min=business.buffer_min,
        exclude_id=appointment.id,
    )

    appointment.start_at = new_start_at
    appointment.end_at = new_end_at
    try:
        await schedule_reminders(session, appointment, now=now)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise SlotTakenError("Это время уже занято. Выберите другой слот.") from exc

    return appointment


async def list_client_appointments(
    session: AsyncSession,
    telegram_id: int,
) -> list[Appointment]:
    result = await session.execute(
        select(Appointment)
        .join(Client)
        .where(Client.telegram_id == telegram_id)
        .options(
            joinedload(Appointment.service),
            joinedload(Appointment.staff),
            joinedload(Appointment.business),
        )
        .order_by(Appointment.start_at.desc())
    )
    return list(result.scalars().unique())


async def get_appointment(session: AsyncSession, appointment_id: uuid.UUID) -> Appointment:
    result = await session.execute(
        select(Appointment)
        .where(Appointment.id == appointment_id)
        .options(
            joinedload(Appointment.service),
            joinedload(Appointment.staff),
            joinedload(Appointment.client),
            joinedload(Appointment.business),
        )
    )
    appointment = result.scalar_one_or_none()
    if appointment is None:
        raise NotFoundError("Запись не найдена.")
    return appointment
