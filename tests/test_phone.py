from app.utils.phone import normalize_phone, phone_digits


def test_normalizes_russian_number_starting_with_8() -> None:
    assert normalize_phone("8 (999) 123-45-67") == "+79991234567"


def test_normalizes_russian_number_starting_with_7() -> None:
    assert normalize_phone("+7 999 123-45-67") == "+79991234567"


def test_normalizes_ten_digit_number() -> None:
    assert normalize_phone("9991234567") == "+79991234567"


def test_keeps_other_international_number() -> None:
    assert normalize_phone("+44 20 7946 0958") == "+442079460958"


def test_empty_phone_stays_empty() -> None:
    assert normalize_phone("   ") == ""


def test_phone_digits_strips_formatting() -> None:
    assert phone_digits("+7 (999) 123-45-67") == "79991234567"
