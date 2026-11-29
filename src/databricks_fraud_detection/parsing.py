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

def split_errors(text: str | None) -> list[str]:
    """Split a raw errors value like 'Bad PIN,Insufficient Balance' into a list.

    Surrounding spaces are trimmed from each error.
    Returns an empty list when there are no errors.
    """
    if not text:
        return []
    return [e.strip() for e in text.split(",")]