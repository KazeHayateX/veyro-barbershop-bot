from datetime import datetime, timedelta

from app.domain.exceptions import BookingRuleError


def can_cancel(start_at: datetime, now: datetime, cancellation_hours: int) -> bool:
    if start_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("datetimes must be timezone-aware")
    return start_at - now >= timedelta(hours=cancellation_hours)


def can_book(
    start_at: datetime,
    now: datetime,
    *,
    lead_time_min: int,
    horizon_days: int,
) -> bool:
    if start_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("datetimes must be timezone-aware")
    if start_at - now < timedelta(minutes=lead_time_min):
        return False
    return start_at - now <= timedelta(days=horizon_days)


def ensure_can_book(
    start_at: datetime,
    now: datetime,
    *,
    lead_time_min: int,
    horizon_days: int,
) -> None:
    if start_at <= now:
        raise BookingRuleError("Нельзя записаться на прошедшее время.")
    if start_at - now < timedelta(minutes=lead_time_min):
        raise BookingRuleError(
            f"Записаться можно не позднее чем за {lead_time_min // 60} ч."
        )
    if start_at - now > timedelta(days=horizon_days):
        raise BookingRuleError(
            f"Записаться можно не более чем на {horizon_days} дней вперёд."
        )


def ensure_can_cancel(
    start_at: datetime,
    now: datetime,
    cancellation_hours: int,
) -> None:
    if not can_cancel(start_at, now, cancellation_hours):
        raise BookingRuleError(
            f"Отменить запись можно не позднее чем за {cancellation_hours} ч."
        )
