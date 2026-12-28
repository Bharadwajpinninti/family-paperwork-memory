"""Date rules. Plain Python does the date maths, never the AI."""

import calendar
from datetime import date


def add_months(start: date, months: int) -> date:
    """Return the date `months` after `start`.

    If that day does not exist, use the last day of the month:
        31 Jan 2026 + 1 month  -> 28 Feb 2026
        15 Dec 2026 + 2 months -> 15 Feb 2027
    """
    total = start.year * 12 + (start.month - 1) + months
    year, month_index = divmod(total, 12)
    month = month_index + 1  # month_index is 0 to 11, real months are 1 to 12
    last_day = calendar.monthrange(year, month)[1]
    day = min(start.day, last_day)  # 31 Jan + 1 month becomes 28 Feb
    return date(year, month, day)


def calculate_expiry(purchase_date: date | None, warranty_months: int | None) -> date | None:
    """Return the warranty end date, or None if either input is missing.

    We treat a 12-month warranty bought on 10 Jan 2026 as ending 10 Jan 2027.
    """
    if purchase_date is None or warranty_months is None:
        return None
    return add_months(purchase_date, warranty_months)


def find_date_warnings(
    purchase_date: date | None,
    due_date: date | None,
    expiry_date: date | None,
    today: date,
) -> list[str]:
    """Return a message for each impossible or suspicious date.

    Use exactly these messages, in this order:
    - "Due date is before the bill date"
    - "Expiry date is before the purchase date"
    - "Bill date is in the future"

    Skip a check when a date it needs is None. Equal dates are fine.
    """
    warnings = []
    if purchase_date and due_date and due_date < purchase_date:
        warnings.append("Due date is before the bill date")
    if purchase_date and expiry_date and expiry_date < purchase_date:
        warnings.append("Expiry date is before the purchase date")
    if purchase_date and purchase_date > today:
        warnings.append("Bill date is in the future")
    return warnings
