from datetime import date
from decimal import Decimal

import pytest

from app.text_tools import find_amounts, find_dates


@pytest.mark.parametrize("text", [
    "05/03/2026", "5-3-2026", "05.03.26", "2026-03-05",
    "5 March 2026", "05-Mar-2026", "5th Mar, 2026", "March 5, 2026",
])
def test_common_date_styles(text):
    assert find_dates(f"Date: {text} thank you") == [date(2026, 3, 5)]


def test_impossible_date_is_ignored():
    assert find_dates("31/02/2026") == []


def test_amount_styles():
    assert find_amounts("Rs. 1,32,499.00 or 499/- or INR 75.5") == [
        Decimal("132499.00"), Decimal("499"), Decimal("75.5")]


def test_dates_are_not_amounts():
    assert find_amounts("05/03/2026") == []
