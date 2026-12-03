from __future__ import annotations

from datetime import datetime
from html import escape

from app.db.models import Appointment, Business, Client, Service, Staff
from app.utils.datetime import format_appointment_datetime

STATUS_LABELS = {
    "confirmed": "Подтверждена",
    "cancelled_by_client": "Отменена клиентом",
    "cancelled_by_admin": "Отменена администратором",
    "completed": "Завершена",
    "no_show": "Не пришёл",
}


def format_price(cents: int) -> str:
    return f"{cents / 100:,.0f} ₽".replace(",", " ")


def banner_caption(business: Business) -> str:
    return (
        f"<b>{business.name}</b>\n"
        "Премиальный уход и запись за пару минут."
    )


def main_menu_text(business: Business) -> str:
    contacts = []
    if business.address:
        contacts.append(f"📍 {business.address}")
    if business.phone:
        contacts.append(f"📞 {business.phone}")
    extra = "\n".join(contacts)
    return (
        f"Привет! Это бот барбершопа <b>{business.name}</b>.\n\n"
        "Здесь можно записаться к мастеру, посмотреть свои записи "
        "и перенести визит."
        + (f"\n\n{extra}" if extra else "")
        + "\n\nВыберите действие ниже 👇"
    )


def choose_service_text(services: list[Service]) -> str:
    lines = [
        "✂️ <b>Шаг 1 из 5 · Услуга</b>",
        "",
        "Выберите услугу:",
        "",
    ]
    for service in services:
        lines.append(
            f"• <b>{service.name}</b> — {service.duration_min} мин · "
            f"{format_price(service.price_cents)}"
        )
    return "\n".join(lines)


def choose_staff_text(service: Service) -> str:
    return (
        "💈 <b>Шаг 2 из 5 · Мастер</b>\n\n"
        f"Услуга: <b>{service.name}</b>\n"
        "Выберите мастера:"
    )


def choose_date_text(service: Service, staff: Staff | None) -> str:
    master = f"Мастер: <b>{staff.name}</b>\n" if staff else "Мастер: <b>любой</b>\n"
    return (
        "📅 <b>Шаг 3 из 5 · Дата</b>\n\n"
        f"Услуга: <b>{service.name}</b>\n"
        f"{master}"
        "Выберите день:"
    )


def no_slots_text() -> str:
    return "На эту дату свободных слотов нет. Попробуйте выбрать другой день."


def confirm_text(
    service: Service,
    staff: Staff,
    start_at: datetime,
    business: Business,
) -> str:
    return (
        "✅ <b>Шаг 4 из 5 · Подтверждение</b>\n\n"
        "Проверьте запись:\n\n"
        f"Услуга: <b>{service.name}</b>\n"
        f"Мастер: <b>{staff.name}</b>\n"
        f"Дата: <b>{format_appointment_datetime(start_at, business.timezone)}</b>\n"
        f"Длительность: {service.duration_min} мин\n"
        f"Цена: {format_price(service.price_cents)}\n\n"
        "Всё верно?"
    )


def ask_phone_text() -> str:
    return (
        "📱 <b>Шаг 5 из 5 · Телефон</b>\n\n"
        "Для записи нужен номер телефона. Нажмите кнопку ниже "
        "или отправьте номер сообщением.\n\n"
        "Отправляя номер, вы соглашаетесь на обработку персональных данных."
    )


def success_text(appointment: Appointment, business: Business) -> str:
    return (
        "🎉 <b>Готово! Вы записаны.</b>\n\n"
        f"Услуга: <b>{appointment.service.name}</b>\n"
        f"Мастер: <b>{appointment.staff.name}</b>\n"
        f"Дата: <b>{format_appointment_datetime(appointment.start_at, business.timezone)}</b>\n\n"
        "Если планы изменятся, запись можно перенести или отменить "
        f"не позднее чем за {business.cancellation_hours} ч."
    )


def reschedule_success_text(appointment: Appointment, business: Business) -> str:
    return (
        "✅ <b>Запись перенесена.</b>\n\n"
        f"Услуга: <b>{appointment.service.name}</b>\n"
        f"Мастер: <b>{appointment.staff.name}</b>\n"
        f"Новое время: <b>{format_appointment_datetime(appointment.start_at, business.timezone)}</b>"
    )


def booking_card_text(appointment: Appointment, business: Business) -> str:
    return (
        f"<b>{appointment.service.name}</b>\n"
        f"Мастер: {appointment.staff.name}\n"
        f"Дата: {format_appointment_datetime(appointment.start_at, business.timezone)}\n"
        f"Статус: {STATUS_LABELS.get(appointment.status, appointment.status)}\n"
        f"Цена: {format_price(appointment.price_cents)}"
    )


def my_bookings_text() -> str:
    return "📋 <b>Ваши записи:</b>"


def no_bookings_text() -> str:
    return "У вас пока нет записей. Нажмите «Записаться», чтобы выбрать время."


def cancel_confirm_text() -> str:
    return "⚠️ <b>Точно отменить запись?</b>"


def cancel_success_text() -> str:
    return "✅ Запись отменена. Если захотите записаться снова — нажмите «Записаться»."


def admin_new_booking_text(
    appointment: Appointment,
    client: Client,
    business: Business,
) -> str:
    phone = escape(client.phone or "—")
    client_name = escape(f"{client.first_name} {client.last_name or ''}".strip())
    return (
        "🆕 Новая запись\n\n"
        f"Услуга: <b>{appointment.service.name}</b>\n"
        f"Мастер: <b>{appointment.staff.name}</b>\n"
        f"Время: <b>{format_appointment_datetime(appointment.start_at, business.timezone)}</b>\n"
        f"Клиент: {client_name}\n"
        f"Телефон: {phone}"
    )
