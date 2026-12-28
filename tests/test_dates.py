from datetime import date

import pytest

from app.dates import add_months, calculate_expiry, find_date_warnings

TODAY = date(2026, 12, 27)


@pytest.mark.parametrize(
    ("start", "months", "expected"),
    [
        (date(2026, 1, 10), 12, date(2027, 1, 10)),
        (date(2026, 12, 15), 2, date(2027, 2, 15)),
        (date(2026, 11, 5), 1, date(2026, 12, 5)),
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2028, 1, 31), 1, date(2028, 2, 29)),
        (date(2028, 2, 29), 12, date(2029, 2, 28)),
    ],
)
def test_add_months(start, months, expected):
    assert add_months(start, months) == expected


def test_expiry_is_calculated():
    assert calculate_expiry(date(2026, 1, 10), 24) == date(2028, 1, 10)


def test_expiry_is_never_guessed():
    assert calculate_expiry(None, 12) is None
    assert calculate_expiry(date(2026, 1, 10), None) is None


def test_good_dates_give_no_warnings():
    assert find_date_warnings(date(2026, 12, 1), date(2026, 12, 20), None, TODAY) == []


def test_equal_dates_are_fine():
    assert find_date_warnings(TODAY, TODAY, TODAY, TODAY) == []


def test_missing_dates_are_skipped():
    assert find_date_warnings(None, date(2020, 1, 1), date(2020, 1, 1), TODAY) == []


def test_all_warnings_in_order():
    result = find_date_warnings(
        date(2027, 1, 10), date(2027, 1, 1), date(2027, 1, 2), TODAY
    )
    assert result == [
        "Due date is before the bill date",
        "Expiry date is before the purchase date",
        "Bill date is in the future",
    ]
