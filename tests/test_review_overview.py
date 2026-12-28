from datetime import date
from decimal import Decimal

from app.models import PaperType, StoredPaper
from app.overview import monthly_spending, upcoming
from app.review import missing_dates, source_of

TODAY = date(2026, 12, 27)
A, B = date(2026, 1, 1), date(2026, 2, 2)


def paper(pid=1, kind="bill", **fields):
    for name in ("purchase_date", "due_date", "expiry_date"):
        if name in fields:
            fields[f"{name}_source"] = "written"
    return StoredPaper(id=pid, paper_type=kind, **fields)


def test_source_changes_to_user_only_after_an_edit():
    assert source_of(A, A, "written") == "written"
    assert source_of(B, A, "written") == "user"
    assert source_of(A, None, None) == "user"
    assert source_of(None, A, "written") is None


def test_missing_dates_depend_on_the_type():
    empty = {"purchase_date": A, "due_date": None, "expiry_date": None}
    assert missing_dates(PaperType.BILL, empty) == ["due_date"]
    assert missing_dates(PaperType.WARRANTY, empty) == ["expiry_date"]
    assert missing_dates(PaperType.OTHER, empty) == []


def test_upcoming_keeps_late_and_unknown_but_not_paid():
    papers = [
        paper(1, due_date=date(2026, 12, 20), is_paid=False),
        paper(2, due_date=date(2027, 1, 5)),
        paper(3, due_date=date(2027, 1, 5), is_paid=True),
        paper(4, due_date=date(2027, 6, 1)),
        paper(5, "warranty", expiry_date=date(2027, 1, 1)),
        paper(6, "warranty", expiry_date=date(2026, 12, 1)),
    ]
    events = upcoming(papers, TODAY, 30)
    assert [(e.paper_id, e.kind, e.days_left) for e in events] == [
        (1, "due", -7), (5, "expiry", 5), (2, "due", 9)]


def test_spending_skips_warranties_and_unknowns():
    papers = [
        paper(1, amount="100.10", purchase_date=A),
        paper(2, amount="50.20", purchase_date=A),
        paper(3, "receipt", amount="10", purchase_date=B),
        paper(4, "warranty", amount="999", purchase_date=A),
        paper(5, amount="77"),
    ]
    assert monthly_spending(papers) == [
        {"month": "2026-01", "paper_type": "bill", "total": Decimal("150.30")},
        {"month": "2026-02", "paper_type": "receipt", "total": Decimal("10")},
    ]
