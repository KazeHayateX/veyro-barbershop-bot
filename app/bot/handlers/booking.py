from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from datetime import time as dt_time
from zoneinfo import ZoneInfo

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import (
    after_booking_keyboard,
    back_to_dates_keyboard,
    confirm_keyboard,
    dates_keyboard,
    phone_keyboard,
    remove_keyboard,
    services_keyboard,
    slots_keyboard,
    staff_keyboard,
)
from app.bot.states import BookingStates
from app.bot.texts import (
    admin_new_booking_text,
    ask_phone_text,
    choose_date_text,
    choose_service_text,
    choose_staff_text,
    confirm_text,
    main_menu_text,
    no_slots_text,
    reschedule_success_text,
    success_text,
)
from app.config import get_settings
from app.db.models import Appointment, Business, Client, Service, Staff
from app.domain.exceptions import BarberBotError
from app.services.booking import (
    create_appointment,
    get_appointment,
    get_or_create_client,
    reschedule_appointment,
)
from app.services.catalog import (
    get_business,
    get_service,
    get_staff,
    list_services,
    list_staff_for_service,
)
from app.services.schedule import get_available_slots
from app.utils.datetime import format_date
from app.utils.phone import normalize_phone, phone_digits

router = Router(name="booking")

Event = CallbackQuery | Message


async def _answer(event: Event, text: str, keyboard=None) -> None:
    if isinstance(event, CallbackQuery):
        await event.message.edit_text(text, reply_markup=keyboard)
    else:
        await event.answer(text, reply_markup=keyboard)


async def _get_selected(
    session: AsyncSession, data: dict
) -> tuple[Business, Service, Staff | None]:
    business = await get_business(session)
    service = await get_service(session, uuid.UUID(data["service_id"]))
    staff_id = data.get("staff_id")
    staff = await get_staff(session, uuid.UUID(staff_id)) if staff_id else None
    return business, service, staff


async def _show_services(event: Event, state: FSMContext, session: AsyncSession) -> None:
    business = await get_business(session)
    services = await list_services(session, business.id, active_only=True)
    if not services:
        await _answer(event, "Пока нет доступных услуг. Попробуйте позже.")
        return
    await state.clear()
    await state.set_state(BookingStates.choosing_service)
    await _answer(event, choose_service_text(services), services_keyboard(services))


async def _show_staff(
    event: Event,
    state: FSMContext,
    session: AsyncSession,
    service: Service,
) -> None:
    business = await get_business(session)
    staff_members = await list_staff_for_service(session, business.id, service.id)
    if not staff_members:
        await _answer(event, "Для этой услуги пока нет мастеров.")
        return
    await state.set_state(BookingStates.choosing_staff)
    await _answer(event, choose_staff_text(service), staff_keyboard(staff_members))


async def _show_dates(
    event: Event,
    state: FSMContext,
    session: AsyncSession,
    service: Service,
    staff: Staff | None,
) -> None:
    business = await get_business(session)
    tz = ZoneInfo(business.timezone)
    today = datetime.now(UTC).astimezone(tz).date()
    days = [today + timedelta(days=offset) for offset in range(14)]
    await state.set_state(BookingStates.choosing_date)
    await _answer(event, choose_date_text(service, staff), dates_keyboard(days, tz))


async def _show_slots(
    event: Event,
    state: FSMContext,
    session: AsyncSession,
    service: Service,
    staff: Staff | None,
    selected_day: date,
) -> None:
    business = await get_business(session)
    tz = ZoneInfo(business.timezone)
    slots = await get_available_slots(
        session,
        business,
        service,
        day=selected_day,
        staff_id=staff.id if staff else None,
    )
    day_text = format_date(
        datetime.combine(selected_day, dt_time.min, tzinfo=tz),
        business.timezone,
    )
    if not slots:
        await _answer(
            event,
            f"На {day_text} свободных слотов нет.\n\n{no_slots_text()}",
            back_to_dates_keyboard(),
        )
        return
    await state.set_state(BookingStates.choosing_time)
    await _answer(
        event,
        f"🕐 <b>Шаг 3 из 5 · Время</b>\n\nСвободное время на <b>{day_text}</b>:",
        slots_keyboard(slots, tz),
    )


async def _create_or_reschedule(
    *,
    session: AsyncSession,
    bot: Bot,
    state: FSMContext,
    client: Client,
    business: Business,
    service: Service,
    staff: Staff,
    start_at: datetime,
) -> tuple[Appointment, str]:
    data = await state.get_data()
    reschedule_id = data.get("reschedule_id")

    if reschedule_id:
        appointment = await get_appointment(session, uuid.UUID(reschedule_id))
        appointment = await reschedule_appointment(
            session,
            appointment,
            new_start_at=start_at,
            actor="client",
            enforce_client_policy=True,
        )
        return appointment, reschedule_success_text(appointment, business)

    appointment = await create_appointment(
        session,
        business=business,
        service=service,
        staff=staff,
        client=client,
        start_at=start_at,
    )
    settings = get_settings()
    admin_chat_id = business.admin_telegram_id or settings.admin_telegram_id
    if admin_chat_id:
        try:
            await bot.send_message(
                admin_chat_id,
                admin_new_booking_text(appointment, client, business),
            )
        except Exception:  # noqa: BLE001
            pass
    return appointment, success_text(appointment, business)


@router.message(Command("book"))
async def cmd_book(message: Message, state: FSMContext, session: AsyncSession) -> None:
    await _show_services(message, state, session)


@router.callback_query(F.data == "menu:book")
async def menu_book(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    await _show_services(callback, state, session)


@router.callback_query(F.data.startswith("book:service:"))
async def choose_service(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    service_id = callback.data.split(":", 2)[2]
    try:
        service = await get_service(session, uuid.UUID(service_id))
    except (ValueError, BarberBotError):
        await callback.message.answer("Услуга не найдена. Начните заново.")
        return
    if not service.is_active:
        await callback.message.answer("Эта услуга сейчас недоступна.")
        return
    await state.clear()
    await state.update_data(service_id=str(service.id))
    await _show_staff(callback, state, session, service)


@router.callback_query(F.data.startswith("book:staff:"))
async def choose_staff(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    value = callback.data.split(":", 2)[2]
    data = await state.get_data()
    if "service_id" not in data:
        await callback.message.answer("Начните запись заново: /book")
        return
    service = await get_service(session, uuid.UUID(data["service_id"]))
    staff = None
    if value != "any":
        try:
            staff = await get_staff(session, uuid.UUID(value))
        except (ValueError, BarberBotError):
            await callback.message.answer("Мастер не найден. Начните заново.")
            return
    await state.update_data(staff_id=str(staff.id) if staff else None)
    await _show_dates(callback, state, session, service, staff)


@router.callback_query(F.data.startswith("book:date:"))
async def choose_date(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    selected_day = date.fromisoformat(callback.data.split(":", 2)[2])
    data = await state.get_data()
    if "service_id" not in data:
        await callback.message.answer("Начните запись заново: /book")
        return
    business, service, staff = await _get_selected(session, data)
    await state.update_data(day=selected_day.isoformat())
    await _show_slots(callback, state, session, service, staff, selected_day)


@router.callback_query(F.data == "book:back_date")
async def back_to_dates(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    data = await state.get_data()
    if "service_id" not in data:
        await callback.message.answer("Начните запись заново: /book")
        return
    _, service, staff = await _get_selected(session, data)
    await _show_dates(callback, state, session, service, staff)


@router.callback_query(F.data == "book:back_staff")
async def back_to_services(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    await _show_services(callback, state, session)


@router.callback_query(F.data.startswith("book:slot:"))
async def choose_slot(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    parts = callback.data.split(":")
    if len(parts) != 4:
        await callback.message.answer("Некорректный слот. Начните заново.")
        return
    staff_hex, timestamp = parts[2], parts[3]
    data = await state.get_data()
    if "service_id" not in data:
        await callback.message.answer("Начните запись заново: /book")
        return
    business, service, _ = await _get_selected(session, data)
    staff = await get_staff(session, uuid.UUID(hex=staff_hex))
    start_at = datetime.fromtimestamp(int(timestamp), UTC)
    await state.update_data(
        staff_id=str(staff.id),
        slot_ts=int(timestamp),
    )
    await state.set_state(BookingStates.confirming)
    await _answer(
        callback,
        confirm_text(service, staff, start_at, business),
        confirm_keyboard(),
    )


@router.callback_query(F.data == "book:confirm")
async def confirm_booking(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    await callback.answer()
    data = await state.get_data()
    if "service_id" not in data or "staff_id" not in data or "slot_ts" not in data:
        await callback.message.answer("Данные записи потерялись. Начните заново: /book")
        return

    business, service, staff = await _get_selected(session, data)
    if staff is None:
        await callback.message.answer("Мастер не выбран. Начните заново: /book")
        return

    client = await get_or_create_client(
        session,
        telegram_id=callback.from_user.id,
        first_name=callback.from_user.first_name or "",
        last_name=callback.from_user.last_name,
        username=callback.from_user.username,
    )
    if not client.phone:
        await session.commit()
        await state.update_data(client_id=str(client.id))
        await state.set_state(BookingStates.waiting_phone)
        await callback.message.answer(ask_phone_text(), reply_markup=phone_keyboard())
        return

    start_at = datetime.fromtimestamp(int(data["slot_ts"]), UTC)
    try:
        appointment, text = await _create_or_reschedule(
            session=session,
            bot=bot,
            state=state,
            client=client,
            business=business,
            service=service,
            staff=staff,
            start_at=start_at,
        )
    except BarberBotError as exc:
        await state.clear()
        await callback.message.answer(
            f"{exc}\n\nНажмите /book, чтобы начать заново.",
        )
        return

    await state.clear()
    await callback.message.edit_text(text, reply_markup=after_booking_keyboard(business))


async def _save_phone_and_finish(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    phone: str,
) -> None:
    digits = phone_digits(phone)
    if len(digits) < 10:
        await message.answer(
            "Похоже, номер некорректный. Отправьте номер ещё раз или нажмите кнопку.",
            reply_markup=phone_keyboard(),
        )
        return

    data = await state.get_data()
    client_id = data.get("client_id")
    if not client_id:
        await message.answer("Начните запись заново: /book")
        return
    client = await session.get(Client, uuid.UUID(client_id))
    if client is None:
        await message.answer("Клиент не найден. Начните заново: /book")
        return
    client.phone = normalize_phone(phone)
    client.consent_at = client.consent_at or datetime.now(UTC)
    await session.commit()

    business, service, staff = await _get_selected(session, data)
    if staff is None:
        await message.answer("Мастер не выбран. Начните заново: /book")
        return
    start_at = datetime.fromtimestamp(int(data["slot_ts"]), UTC)
    try:
        appointment, text = await _create_or_reschedule(
            session=session,
            bot=bot,
            state=state,
            client=client,
            business=business,
            service=service,
            staff=staff,
            start_at=start_at,
        )
    except BarberBotError as exc:
        await state.clear()
        await message.answer(f"{exc}\n\nНажмите /book, чтобы начать заново.")
        return

    await state.clear()
    await message.answer(text, reply_markup=remove_keyboard())
    await message.answer(
        main_menu_text(business),
        reply_markup=after_booking_keyboard(business),
    )


@router.message(BookingStates.waiting_phone, F.contact)
async def phone_from_contact(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    if message.contact is None:
        return
    await _save_phone_and_finish(
        message, state, session, bot, message.contact.phone_number
    )


@router.message(BookingStates.waiting_phone, F.text)
async def phone_from_text(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    await _save_phone_and_finish(message, state, session, bot, message.text or "")


@router.message(Command("cancel"))
async def cancel_flow(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Действие отменено.")
