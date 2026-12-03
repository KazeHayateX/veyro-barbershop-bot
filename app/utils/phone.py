import re


def normalize_phone(value: str) -> str:
    """Bring Russian phone numbers to the +7XXXXXXXXXX form.

    Other numbers are kept as digits with a leading plus.
    """
    value = value.strip()
    digits = re.sub(r"\D", "", value)
    if not digits:
        return value
    if len(digits) == 11 and digits[0] in {"7", "8"}:
        return "+7" + digits[1:]
    if len(digits) == 10:
        return "+7" + digits
    return "+" + digits


def phone_digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")
