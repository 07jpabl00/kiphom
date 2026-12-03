"""Parsing and sanity checks for the measurements the user types.

Pure functions (no Telegram), so they are easy to test.
The range check only catches typos (e.g. 150 instead of 15); deciding if a
value complies with the standard is engine/rules.py's job, never the bot's.
"""

import re

MAX_CM = 100.0

_NUMBER_RE = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(cm)?\s*$", re.IGNORECASE)

# Error codes returned by parse_measurement
INVALID = "invalid"
OUT_OF_RANGE = "out_of_range"


def parse_measurement(text: str, unit: str = "cm") -> tuple[float | None, str | None]:
    """Return (value, None) if valid, or (None, error_code).

    Accepts "12", "12.5", "12,5", "12 cm", "12CM".
    """
    match = _NUMBER_RE.match(text or "")
    if not match:
        return None, INVALID
    value = float(match.group(1).replace(",", "."))
    if value <= 0:
        return None, OUT_OF_RANGE
    if unit == "cm" and value > MAX_CM:
        return None, OUT_OF_RANGE
    return value, None


def format_value(value: float) -> str:
    """12.0 -> "12", 12.5 -> "12,5" (Spanish decimal comma)."""
    text = f"{value:g}"
    return text.replace(".", ",")
