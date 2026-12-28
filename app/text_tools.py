"""Finds dates and money amounts in text with plain Python rules."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

MONTHS = {
    name: number
    for number, name in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun",
         "jul", "aug", "sep", "oct", "nov", "dec"], start=1)
}
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_YEAR = r"(\d{4}|\d{2})"

ISO_DATE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
NUMBER_DATE = re.compile(rf"\b(\d{{1,2}})\s?[/.\-]\s?(\d{{1,2}})\s?[/.\-]\s?{_YEAR}\b")
DAY_MONTH_DATE = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s\-/.]*{_MONTH}[\s\-/.,]*{_YEAR}\b", re.I)
MONTH_DAY_DATE = re.compile(
    rf"\b{_MONTH}[\s\-.]*(\d{{1,2}})(?:st|nd|rd|th)?[\s,]+(\d{{4}})\b", re.I)

AMOUNT = re.compile(r"(?<![\d.,/\-])(\d{1,3}(?:,\d{2,3})+|\d+)(\.\d{1,2})?(?!\d|/\d)")


def make_date(year: str, month: int, day: str) -> date | None:
    full_year = int(year) + 2000 if len(year) == 2 else int(year)
    try:
        return date(full_year, month, int(day))
    except ValueError:  # for example 31 February
        return None


def find_dates(text: str) -> list[date]:
    """Return every date in the text, in order. Numbers are read day first."""
    found = []
    for m in ISO_DATE.finditer(text):
        found.append((m.start(), make_date(m[1], int(m[2]), m[3])))
    for m in NUMBER_DATE.finditer(text):
        found.append((m.start(), make_date(m[3], int(m[2]), m[1])))
    for m in DAY_MONTH_DATE.finditer(text):
        found.append((m.start(), make_date(m[3], MONTHS[m[2][:3].lower()], m[1])))
    for m in MONTH_DAY_DATE.finditer(text):
        found.append((m.start(), make_date(m[3], MONTHS[m[1][:3].lower()], m[2])))
    return [day for _, day in sorted(found, key=lambda pair: pair[0]) if day]


def find_amounts(text: str) -> list[Decimal]:
    """Return every number that could be money, in order."""
    amounts = []
    for m in AMOUNT.finditer(text):
        try:
            amounts.append(Decimal(m[0].replace(",", "")))
        except InvalidOperation:
            continue
    return amounts
