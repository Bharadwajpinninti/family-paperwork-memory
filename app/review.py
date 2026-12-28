"""Helps the user check a paper before saving: sources, missing dates, warnings."""

from datetime import date

from app.models import DateSource, PaperType

# The dates worth asking about for each type of paper.
IMPORTANT_DATES = {
    PaperType.BILL: ["purchase_date", "due_date"],
    PaperType.RECEIPT: ["purchase_date"],
    PaperType.WARRANTY: ["purchase_date", "expiry_date"],
    PaperType.INSURANCE: ["purchase_date", "expiry_date"],
    PaperType.OTHER: [],
}

QUESTIONS = {
    "purchase_date": "What is the date on this paper?",
    "due_date": "When does this have to be paid?",
    "expiry_date": "When does this end or expire?",
}


def missing_dates(paper_type: PaperType, dates: dict[str, date | None]) -> list[str]:
    """Return the important dates that are still empty."""
    return [name for name in IMPORTANT_DATES[paper_type] if dates.get(name) is None]


def source_of(
    value: date | None, earlier: date | None, earlier_source: DateSource | None
) -> DateSource | None:
    """Say where a date came from. If the user changed it, it is the user's."""
    if value is None:
        return None
    if value == earlier and earlier_source is not None:
        return earlier_source
    return DateSource.USER
