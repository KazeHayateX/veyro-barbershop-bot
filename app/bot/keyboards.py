from __future__ import annotations

from datetime import date
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

from aiogram.types import (
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.config import get_settings
from app.db.models import Appointment, Business, Service, Staff
from app.services.schedule import AvailableSlot


def _service_icon(name: str) -> str:
    low = name.lower()
    if "бород" in low and "стриж" in low:
        return "💈"
    if "бород" in low:
        return "🧔"
    return "✂️"


def map_url(address: str) -> str:
    return f"https://yandex.ru/maps/?text={quote_plus(address)}"


def main_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✂️ Записаться", callback_data="menu:book")
    builder.button(text="📋 Мои записи", callback_data="menu:my")
    builder.button(text="📍 Контакты", callback_data="menu:contacts")
    builder.button(text="ℹ️ Помощь", callback_data="menu:help")
    miniapp_url = get_settings().miniapp_url
    if miniapp_url:
        builder.button(
            text="🚀 Открыть приложение",
            web_app=WebAppInfo(url=miniapp_url),
        )
    builder.adjust(1, 2, 1)
    return builder.as_markup()


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🏠 В главное меню", callback_data="menu:main")
    return builder.as_markup()


def contacts_keyboard(business: Business) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if business.address:
        builder.button(text="🗺 Маршрут", url=map_url(business.address))
    builder.button(text="🏠 В главное меню", callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()


def after_booking_keyboard(business: Business) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📋 Мои записи", callback_data="menu:my")
    if business.address:
        builder.button(text="🗺 Маршрут", url=map_url(business.address))
    builder.button(text="🏠 В главное меню", callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()


def services_keyboard(services: list[Service]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for service in services:
        builder.button(
            text=f"{_service_icon(service.name)} {service.name}",
            callback_data=f"book:service:{service.id}",
        )
    builder.button(text="⬅️ Назад", callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()


def staff_keyboard(staff_members: list[Staff]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for staff in staff_members:
        builder.button(text=f"💈 {staff.name}", callback_data=f"book:staff:{staff.id}")
    builder.button(text="🎲 Любой мастер", callback_data="book:staff:any")
    builder.button(text="⬅️ Назад", callback_data="menu:book")
    builder.adjust(1)
    return builder.as_markup()


def dates_keyboard(days: list[date], tz: ZoneInfo) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    weekdays = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
    for day in days:
        label = f"{day.strftime('%d.%m')} · {weekdays[day.weekday()]}"
        builder.button(text=f"📅 {label}", callback_data=f"book:date:{day.isoformat()}")
    builder.button(text="⬅️ Назад", callback_data="book:back_staff")
    builder.adjust(2)
    return builder.as_markup()


def slots_keyboard(slots: list[AvailableSlot], tz: ZoneInfo) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for slot in slots:
        local = slot.start_at.astimezone(tz)
        callback = (
            f"book:slot:{slot.staff.id.hex}:{int(slot.start_at.timestamp())}"
        )
        builder.button(
            text=f"🕐 {local:%H:%M} · {slot.staff.name}",
            callback_data=callback,
        )
    builder.button(text="📅 Другая дата", callback_data="book:back_date")
    builder.adjust(2)
    return builder.as_markup()


def confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data="book:confirm")
    builder.button(text="↩️ Выбрать другое время", callback_data="book:back_date")
    builder.adjust(1)
    return builder.as_markup()


def phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Поделиться контактом", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def remove_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def my_bookings_keyboard(appointments: list[Appointment]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for appointment in appointments:
        local = appointment.start_at.astimezone(ZoneInfo(appointment.business.timezone))
        builder.button(
            text=f"📋 {local:%d.%m %H:%M} · {appointment.service.name}",
            callback_data=f"my:view:{appointment.id}",
        )
    builder.button(text="✂️ Записаться", callback_data="menu:book")
    builder.button(text="🏠 В главное меню", callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()


def booking_actions_keyboard(appointment_id) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🔄 Перенести", callback_data=f"my:resched:{appointment_id}")
    builder.button(text="❌ Отменить", callback_data=f"my:cancel_ask:{appointment_id}")
    builder.button(text="📋 Мои записи", callback_data="menu:my")
    builder.button(text="🏠 В главное меню", callback_data="menu:main")
    builder.adjust(1, 1, 2)
    return builder.as_markup()


def cancel_confirm_keyboard(appointment_id) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Да, отменить", callback_data=f"my:cancel:{appointment_id}")
    builder.button(text="↩️ Нет, назад", callback_data=f"my:view:{appointment_id}")
    builder.adjust(1)
    return builder.as_markup()


def back_to_dates_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📅 Другая дата", callback_data="book:back_date")
    builder.button(text="🏠 В главное меню", callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()
