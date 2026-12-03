from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.config import get_settings

MONTHS_GENITIVE = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)

WEEKDAYS = (
    "понедельник",
    "вторник",
    "среда",
    "четверг",
    "пятница",
    "суббота",
    "воскресенье",
)


def get_timezone(name: str | None = None) -> ZoneInfo:
    return ZoneInfo(name or get_settings().business_timezone)


def business_now(tz_name: str | None = None) -> datetime:
    return datetime.now(get_timezone(tz_name))


def make_aware(value: datetime, tz: ZoneInfo) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=tz)
    return value.astimezone(tz)


def to_business_tz(value: datetime, tz_name: str | None = None) -> datetime:
    if value.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(get_timezone(tz_name))


def to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(UTC)


def format_appointment_datetime(value: datetime, tz_name: str | None = None) -> str:
    local = to_business_tz(value, tz_name)
    return (
        f"{local.day} {MONTHS_GENITIVE[local.month - 1]}, "
        f"{local:%H:%M}"
    )


def format_date(value: datetime, tz_name: str | None = None) -> str:
    local = to_business_tz(value, tz_name)
    return f"{local.day} {MONTHS_GENITIVE[local.month - 1]} ({WEEKDAYS[local.weekday()]})"
