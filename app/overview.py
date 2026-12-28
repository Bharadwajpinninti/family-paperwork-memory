"""Works out what is coming up and what was spent. No AI, only dates and sums."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.models import DateSource, PaperType, StoredPaper


@dataclass
class Event:
    paper_id: int
    kind: str  # "due" or "expiry"
    title: str
    event_date: date
    days_left: int  # negative means it has passed
    source: DateSource
    amount: Decimal | None


def title_of(paper: StoredPaper) -> str:
    return " - ".join(part for part in (paper.item, paper.shop) if part) or (
        f"{paper.paper_type.value.title()} #{paper.id}")


def upcoming(papers: list[StoredPaper], today: date, days: int = 30) -> list[Event]:
    """Unpaid dues (including late ones) and expiries within `days`, soonest first."""
    events = []
    for paper in papers:
        # Unknown paid status still shows: missing a due date is the worse mistake.
        if paper.due_date and paper.is_paid is not True:
            left = (paper.due_date - today).days
            if left <= days:
                events.append(Event(paper.id, "due", title_of(paper), paper.due_date,
                                    left, paper.due_date_source, paper.amount))
        if paper.expiry_date:
            left = (paper.expiry_date - today).days
            if 0 <= left <= days:
                events.append(Event(paper.id, "expiry", title_of(paper), paper.expiry_date,
                                    left, paper.expiry_date_source, None))
    return sorted(events, key=lambda event: event.event_date)


def monthly_spending(papers: list[StoredPaper]) -> list[dict]:
    """Total per month and type, by bill date, whether or not it is paid yet.

    Warranty cards are left out: the same purchase usually has a receipt too.
    """
    totals: dict[tuple[str, str], Decimal] = {}
    for paper in papers:
        if paper.amount is None or paper.purchase_date is None:
            continue
        if paper.paper_type == PaperType.WARRANTY:
            continue
        key = (paper.purchase_date.strftime("%Y-%m"), paper.paper_type.value)
        totals[key] = totals.get(key, Decimal(0)) + paper.amount
    return [
        {"month": month, "paper_type": kind, "total": total}
        for (month, kind), total in sorted(totals.items())
    ]
