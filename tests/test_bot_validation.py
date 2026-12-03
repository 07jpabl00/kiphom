import pytest

from bot.validation import INVALID, OUT_OF_RANGE, format_value, parse_measurement


@pytest.mark.parametrize(
    "text,expected",
    [("12", 12.0), ("12.5", 12.5), ("12,5", 12.5), ("12 cm", 12.0), (" 7,25CM ", 7.25), ("100", 100.0)],
)
def test_valid_values(text, expected):
    assert parse_measurement(text) == (expected, None)


@pytest.mark.parametrize("text", ["doce", "no sé", "", "12 mm", "1.000,5", "-3", "abc12"])
def test_invalid_text(text):
    assert parse_measurement(text) == (None, INVALID)


@pytest.mark.parametrize("text", ["0", "0,0", "150", "100.1"])
def test_out_of_range(text):
    assert parse_measurement(text) == (None, OUT_OF_RANGE)


def test_range_only_applies_to_cm():
    assert parse_measurement("150", unit="mm") == (150.0, None)


def test_format_value():
    assert format_value(12.0) == "12"
    assert format_value(12.5) == "12,5"
