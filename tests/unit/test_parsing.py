from decimal import Decimal

from databricks_fraud_detection.parsing import parse_amount,split_errors


def test_positive_amount():
    assert parse_amount("$77.00") == Decimal("77.00")

def test_negative_amount():
    assert parse_amount("$-77.00") == Decimal("-77.00")


def test_amount_with_comma():
    assert parse_amount("$1,657") == Decimal("1657.00")


def test_empty_returns_none():
    assert parse_amount("") is None   

def test_single_error():
    assert split_errors("Bad PIN") == ["Bad PIN"]

def test_multiple_error():
    assert split_errors("Bad PIN , Bad CVV") == ["Bad PIN" , "Bad CVV"]

def test_empty_error():
    assert split_errors("") == []