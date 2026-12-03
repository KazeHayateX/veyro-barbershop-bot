import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.domain.enums import ReminderKind, ReminderStatus
from app.services.reminders import schedule_reminders


class _Result:
    def __init__(self, items):
        self._items = items

    def scalars(self):
        return iter(self._items)


class _FakeSession:
    def __init__(self, existing):
        self._existing = existing
        self.added = []

    async def execute(self, _statement):
        return _Result(self._existing)

    def add(self, item):
        self.added.append(item)


def _reminder(kind: str, send_at: datetime):
    return SimpleNamespace(
        kind=kind,
        send_at=send_at,
        status=ReminderStatus.PENDING.value,
        sent_at=None,
        attempts=0,
        last_error=None,
    )


async def test_short_notice_reschedule_cancels_stale_24h_reminder() -> None:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    old_send_at = now + timedelta(days=2)
    reminder_24h = _reminder(ReminderKind.H24.value, old_send_at)
    reminder_2h = _reminder(ReminderKind.H2.value, now + timedelta(hours=1))
    session = _FakeSession([reminder_24h, reminder_2h])
    appointment = SimpleNamespace(
        id=uuid.uuid4(),
        status="confirmed",
        start_at=now + timedelta(hours=10),
    )

    await schedule_reminders(session, appointment, now=now)

    assert reminder_24h.status == ReminderStatus.CANCELLED.value
    assert reminder_2h.status == ReminderStatus.PENDING.value
    assert reminder_2h.send_at == appointment.start_at - timedelta(hours=2)
    assert session.added == []
