from datetime import UTC, datetime, timedelta

import pytest

from app.domain.exceptions import BookingRuleError
from app.domain.rules import can_book, can_cancel, ensure_can_book, ensure_can_cancel


def test_can_cancel_more_than_two_hours_before() -> None:
    now = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    start = now + timedelta(hours=3)
    assert can_cancel(start, now, cancellation_hours=2) is True


def test_cannot_cancel_less_than_two_hours_before() -> None:
    now = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    start = now + timedelta(hours=1)
    assert can_cancel(start, now, cancellation_hours=2) is False


def test_can_book_within_horizon_and_lead_time() -> None:
    now = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    start = now + timedelta(days=2)
    assert can_book(start, now, lead_time_min=120, horizon_days=60) is True


def test_cannot_book_in_the_past() -> None:
    now = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    with pytest.raises(BookingRuleError):
        ensure_can_book(
            now - timedelta(minutes=1),
            now,
            lead_time_min=120,
            horizon_days=60,
        )


def test_cannot_book_too_far_ahead() -> None:
    now = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    with pytest.raises(BookingRuleError):
        ensure_can_book(
            now + timedelta(days=61),
            now,
            lead_time_min=120,
            horizon_days=60,
        )


def test_ensure_can_cancel_raises_for_late_cancellation() -> None:
    now = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)
    with pytest.raises(BookingRuleError):
        ensure_can_cancel(now + timedelta(minutes=30), now, cancellation_hours=2)
