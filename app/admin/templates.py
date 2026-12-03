from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.admin.csrf import get_csrf_token
from app.domain.enums import AppointmentStatus
from app.utils.datetime import format_appointment_datetime, format_date

BASE_DIR = Path(__file__).resolve().parent

STATUS_LABELS = {
    AppointmentStatus.CONFIRMED.value: "Подтверждена",
    AppointmentStatus.CANCELLED_BY_CLIENT.value: "Отменена клиентом",
    AppointmentStatus.CANCELLED_BY_ADMIN.value: "Отменена админом",
    AppointmentStatus.COMPLETED.value: "Завершена",
    AppointmentStatus.NO_SHOW.value: "Не пришёл",
}

STATUS_CLASSES = {
    AppointmentStatus.CONFIRMED.value: "text-bg-success",
    AppointmentStatus.CANCELLED_BY_CLIENT.value: "text-bg-secondary",
    AppointmentStatus.CANCELLED_BY_ADMIN.value: "text-bg-warning",
    AppointmentStatus.COMPLETED.value: "text-bg-primary",
    AppointmentStatus.NO_SHOW.value: "text-bg-danger",
}


def money(cents: int, currency: str = "RUB") -> str:
    value = cents / 100
    if currency == "RUB":
        return f"{value:,.0f} ₽".replace(",", " ")
    return f"{value:,.2f} {currency}"


templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.globals.update(
    csrf_token=get_csrf_token,
    status_label=lambda value: STATUS_LABELS.get(value, value),
    status_class=lambda value: STATUS_CLASSES.get(value, "text-bg-light"),
    money=money,
    fmt_dt=format_appointment_datetime,
    fmt_date=format_date,
)
