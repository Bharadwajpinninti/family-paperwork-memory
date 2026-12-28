"""The simple baseline: finds details with fixed rules and no AI.

We keep it so we can measure how much the AI really adds.
"""

import re

from app.models import ExtractedPaper
from app.text_tools import find_amounts, find_dates

TYPE_WORDS = [
    ("insurance", ["insurance", "policy", "insured"]),
    ("warranty", ["warranty card", "warranty certificate", "guarantee"]),
    ("bill", ["bill date", "due date", "electricity", "broadband", "water supply"]),
    ("receipt", ["receipt", "invoice", "cash memo", "total"]),
]


def _line_with(lines: list[str], words: list[str], finder):
    """Return the last value on the first line that has one of the words."""
    for word in words:
        for line in lines:
            if word in line.lower():
                values = finder(line)
                if values:
                    return values[-1]
    return None


def extract_with_rules(text: str) -> ExtractedPaper:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    lower = text.lower()

    paper_type = next(
        (name for name, words in TYPE_WORDS if any(w in lower for w in words)), "other"
    )
    months = None
    if m := re.search(r"(\d+)\s*(month|year)", lower):
        months = int(m[1]) * (12 if m[2] == "year" else 1) or None

    item_line = next((l for l in lines if re.match(r"(item|product|model)\b", l, re.I)), None)
    is_paid = None
    if re.search(r"\b(unpaid|not paid|payment pending)\b", lower):
        is_paid = False
    elif re.search(r"\bpaid\b", lower):
        is_paid = True

    return ExtractedPaper(
        paper_type=paper_type,
        item=re.sub(r"^\w+\s*[:\-]?\s*", "", item_line) or None if item_line else None,
        shop=lines[0] if lines else None,
        amount=_line_with(
            lines, ["grand total", "amount payable", "net", "total", "amount"], find_amounts),
        purchase_date=_line_with(
            lines, ["bill date", "invoice date", "purchase", "issue", "date"], find_dates),
        due_date=_line_with(lines, ["due", "pay by", "last date"], find_dates),
        expiry_date=_line_with(lines, ["expir", "valid", "until", "end"], find_dates),
        warranty_months=months,
        is_paid=is_paid,
    )
