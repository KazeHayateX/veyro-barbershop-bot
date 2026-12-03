from enum import StrEnum


class AppointmentStatus(StrEnum):
    CONFIRMED = "confirmed"
    CANCELLED_BY_CLIENT = "cancelled_by_client"
    CANCELLED_BY_ADMIN = "cancelled_by_admin"
    COMPLETED = "completed"
    NO_SHOW = "no_show"

    @property
    def is_active(self) -> bool:
        return self is AppointmentStatus.CONFIRMED

    @property
    def is_terminal(self) -> bool:
        return self is not AppointmentStatus.CONFIRMED


class AppointmentSource(StrEnum):
    BOT = "bot"
    ADMIN = "admin"


class ReminderKind(StrEnum):
    H24 = "24h"
    H2 = "2h"


class ReminderStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"
