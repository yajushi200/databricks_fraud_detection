"""Parsing helpers for raw transaction values (bronze strings → typed values)."""
from decimal import Decimal


def parse_amount(text: str | None) -> Decimal | None:
    """Convert a raw amount like '$-77.00' or '$1,234.50' to a Decimal.

    Returns None for empty or missing values.
    """
    if not text:
        return None
    cleaned = text.replace("$", "").replace(",", "")
    return Decimal(cleaned)