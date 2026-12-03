from __future__ import annotations

import uuid
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.handlers.booking import _show_dates
from app.bot.keyboards import (
    back_to_menu_keyboard,
    booking_actions_keyboard,
    cancel_confirm_keyboard,
    main_menu_keyboard,
    my_bookings_keyboard,
)
from app.bot.texts import (
    booking_card_text,
    cancel_confirm_text,
    cancel_success_text,
    my_bookings_text,
    no_bookings_text,
)
from app.domain.enums import AppointmentStatus
from app.domain.exceptions import BarberBotError
from app.domain.rules import ensure_can_cancel
from app.services.booking import cancel_appointment, get_appointment, list_client_appointments

router = Router(name="my-bookings")


async def _show_list(callback: CallbackQuery, session: AsyncSession) -> None:
    now = datetime.now(UTC)
    appointments = await list_client_appointments(session, callback.from_user.id)
    future = [
        item
        for item in appointments
        if item.status == AppointmentStatus.CONFIRMED.value and item.start_at >= now
    ]
    past = [
        item
        for item in appointments
        if not (item.status == AppointmentStatus.CONFIRMED.value and item.start_at >= now)
    ][:5]

    lines = [my_bookings_text()]
    if past:
        lines.append("\nПоследние прошедшие записи:")
        for item in past:
            local = item.start_at.astimezone(ZoneInfo(item.business.timezone))
            lines.append(f"• {local:%d.%m.%Y %H:%M} — {item.service.name}")
    if not future:
        lines.append("")
        lines.append(no_bookings_text())
    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=my_bookings_keyboard(future) if future else main_menu_keyboard(),
    )


@router.callback_query(F.data == "menu:my")
async def my_bookings(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer()
    await _show_list(callback, session)


@router.callback_query(F.data.startswith("my:view:"))
async def view_booking(
    callback: CallbackQuery,
    session: AsyncSession,
) -> None:
    await callback.answer()
    appointment_id = uuid.UUID(callback.data.split(":", 2)[2])
    appointment = await get_appointment(session, appointment_id)
    if appointment.client.telegram_id != callback.from_user.id:
        await callback.answer("Нет доступа к этой записи", show_alert=True)
        return
    keyboard = (
        booking_actions_keyboard(appointment.id)
        if appointment.status == AppointmentStatus.CONFIRMED.value
        else back_to_menu_keyboard()
    )
    await callback.message.edit_text(
        booking_card_text(appointment, appointment.business),
        reply_markup=keyboard,
    )


@router.callback_query(F.data.startswith("my:cancel_ask:"))
async def cancel_ask(
    callback: CallbackQuery,
    session: AsyncSession,
) -> None:
    await callback.answer()
    appointment_id = uuid.UUID(callback.data.split(":", 2)[2])
    appointment = await get_appointment(session, appointment_id)
    if appointment.client.telegram_id != callback.from_user.id:
        await callback.answer("Нет доступа к этой записи", show_alert=True)
        return
    await callback.message.edit_text(
        cancel_confirm_text(),
        reply_markup=cancel_confirm_keyboard(appointment.id),
    )


@router.callback_query(F.data.startswith("my:cancel:"))
async def cancel_booking(
    callback: CallbackQuery,
    session: AsyncSession,
) -> None:
    await callback.answer()
    appointment_id = uuid.UUID(callback.data.split(":", 2)[2])
    appointment = await get_appointment(session, appointment_id)
    if appointment.client.telegram_id != callback.from_user.id:
        await callback.answer("Нет доступа к этой записи", show_alert=True)
        return
    try:
        await cancel_appointment(
            session,
            appointment,
            actor="client",
            reason="Отменено клиентом",
        )
    except BarberBotError as exc:
        await callback.message.edit_text(
            f"{exc}\n\nСвяжитесь с барбершопом, если нужно изменить запись.",
            reply_markup=back_to_menu_keyboard(),
        )
        return
    await callback.message.edit_text(
        cancel_success_text(),
        reply_markup=main_menu_keyboard(),
    )


@router.callback_query(F.data.startswith("my:resched:"))
async def reschedule_start(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    appointment_id = uuid.UUID(callback.data.split(":", 2)[2])
    appointment = await get_appointment(session, appointment_id)
    if appointment.client.telegram_id != callback.from_user.id:
        await callback.answer("Нет доступа к этой записи", show_alert=True)
        return
    if appointment.status != AppointmentStatus.CONFIRMED.value:
        await callback.answer("Эту запись уже нельзя перенести", show_alert=True)
        return
    try:
        ensure_can_cancel(
            appointment.start_at,
            datetime.now(UTC),
            cancellation_hours=appointment.business.cancellation_hours,
        )
    except BarberBotError as exc:
        await callback.message.edit_text(
            f"{exc}\n\nСвяжитесь с барбершопом, если нужно изменить запись.",
            reply_markup=back_to_menu_keyboard(),
        )
        return

    await state.clear()
    await state.update_data(
        reschedule_id=str(appointment.id),
        service_id=str(appointment.service_id),
        staff_id=str(appointment.staff_id),
    )
    await _show_dates(
        callback,
        state,
        session,
        appointment.service,
        appointment.staff,
    )
