class BarberBotError(Exception):
    """Base application error."""


class BookingRuleError(BarberBotError):
    """Raised when a booking violates a business rule."""


class SlotTakenError(BookingRuleError):
    """Raised when the selected slot is no longer free."""


class NotFoundError(BarberBotError):
    """Raised when an entity is not found."""
