from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
import math


def optional_text(value: object) -> str | None:
    if isinstance(value, bytes):
        return value.decode('utf-8', errors='replace')
    if isinstance(value, (str, int, float, Decimal)) and not isinstance(value, bool):
        return str(value)
    return None


def optional_integer(value: object) -> int | None:
    text = optional_text(value)
    if text is None:
        return None
    try:
        number = Decimal(text)
        if not number.is_finite() or number < 0 or number > 2**64 - 1:
            return None
        return int(number) if number == number.to_integral_value() else None
    except (InvalidOperation, ValueError, OverflowError):
        return None


def optional_float(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) and number >= 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def normalized_row(row: object, description=()) -> dict:
    if not isinstance(row, Mapping):
        if not isinstance(row, (tuple, list)) or not description or len(row) != len(description):
            raise TypeError('Unsupported cursor row shape')
        row = dict(zip((column[0] for column in description), row))
    return {
        name.casefold(): value
        for key, value in row.items()
        if (name := optional_text(key)) is not None
    }
