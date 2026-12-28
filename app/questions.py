"""Answers questions about saved papers.

The AI only works out what is being asked and which papers it is about.
Python then checks the dates and writes the answer, so facts are never made up.
"""

import calendar
import json
import re
from datetime import date
from decimal import Decimal

from app.extract_llm import ask_model
from app.models import PaperType, StoredPaper
from app.overview import title_of

PROMPT = """Work out what a question about household papers is asking.

intent:
- "coverage": is something under warranty or insured, when does it end, what expires
- "due": what must be paid, or when
- "spending": how much money was spent
- "find": show, find or give details of a paper
- "unknown": anything that household papers cannot answer

paper_ids: the ids of the papers in the list that the question is about. Match by
meaning, so "fridge" matches "Refrigerator". Use an empty list if none match, or if
the question is about all papers.
about_all: true if the question names no particular item or shop, for example "What
bills do I need to pay?" or "What expires soon?". False for "Is my fridge covered?"."""


def understand(question: str, papers: list[StoredPaper]) -> dict:
    listing = "\n".join(
        f"id {p.id}: {p.paper_type.value}, item: {p.item}, shop: {p.shop}" for p in papers
    )
    schema = {
        "type": "object",
        "properties": {
            "intent": {"enum": ["coverage", "due", "spending", "find", "unknown"]},
            "paper_ids": {"type": "array", "items": {"enum": [p.id for p in papers]}},
            "about_all": {"type": "boolean"},
        },
        "required": ["intent", "paper_ids", "about_all"],
    }
    content = f"Papers:\n{listing}\n\nQuestion: {question}"
    return json.loads(ask_model(PROMPT, content, schema))


def nice(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def _coverage(paper: StoredPaper, today: date) -> str:
    name = title_of(paper)
    kind = "insurance" if paper.paper_type == PaperType.INSURANCE else "warranty"
    if paper.expiry_date is None:
        return f"**{name}**: I don't know. No {kind} end date is saved for it."
    how = f" (date {paper.expiry_date_source.value})"
    if paper.expiry_date >= today:
        left = (paper.expiry_date - today).days
        return (f"**{name}**: Still covered. The {kind} runs until "
                f"{nice(paper.expiry_date)}{how}. {left} days left.")
    return f"**{name}**: No longer covered. The {kind} ended on {nice(paper.expiry_date)}{how}."


def _due(paper: StoredPaper, today: date) -> str:
    name = title_of(paper)
    money = f", Rs. {paper.amount:,.2f}" if paper.amount is not None else ""
    if paper.is_paid:
        return f"**{name}**{money}: already paid."
    if paper.due_date is None:
        return f"**{name}**{money}: no due date is saved."
    late = " **This is overdue.**" if paper.due_date < today else ""
    return f"**{name}**{money}: due on {nice(paper.due_date)}.{late}"


def find_period(question: str, today: date) -> tuple[int, int | None] | None:
    """Return (year, month) for the time a question names, or None for all time.

    The AI once mixed up "last month" and "this month", so Python does this.
    The month is None when the question is about a whole year.
    """
    text = question.lower()
    last_month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    if re.search(r"\b(last|previous) month\b", text):
        return last_month
    if re.search(r"\b(this|current) month\b", text):
        return today.year, today.month
    if re.search(r"\b(last|previous) year\b", text):
        return today.year - 1, None
    if re.search(r"\b(this|current) year\b", text):
        return today.year, None
    year = re.search(r"\b(20\d\d)\b", text)
    for number in range(1, 13):
        name = calendar.month_name[number].lower()
        # "may" is also an ordinary word, so it needs "in", "for" or "of" before it.
        before = r"\b(?:in|for|of|during) " if name == "may" else r"\b"
        if re.search(rf"{before}(?:{name}|{name[:3]})\b", text):
            if year:
                return int(year[1]), number
            # With no year, use the most recent one.
            return (today.year if number <= today.month else today.year - 1), number
    return (int(year[1]), None) if year else None


def _spending(papers: list[StoredPaper], question: str, today: date) -> tuple[str, list[int]]:
    period = find_period(question, today)
    used = [p for p in papers
            if p.amount is not None and p.paper_type != PaperType.WARRANTY
            and (period is None or (p.purchase_date is not None
                                    and p.purchase_date.year == period[0]
                                    and period[1] in (None, p.purchase_date.month)))]
    when = "in total"
    if period:
        when = f"in {calendar.month_name[period[1]]} {period[0]}" if period[1] else f"in {period[0]}"
    if not used:
        return f"I found no saved spending {when}.", []
    total = sum((p.amount for p in used), Decimal(0))
    count = "1 paper" if len(used) == 1 else f"{len(used)} papers"
    return f"**Rs. {total:,.2f}** {when}, from {count}, by bill date.", [p.id for p in used]


def answer(question: str, papers: list[StoredPaper], today: date) -> dict:
    """Return {"answer": text, "paper_ids": [papers it is based on]}."""
    if not papers:
        return {"answer": "You have no saved papers yet.", "paper_ids": []}
    plan = understand(question, papers)
    chosen = [p for p in papers if p.id in plan["paper_ids"]]
    if re.search(r"\b(expires? soon|expiring)\b", question.lower()):
        plan |= {"intent": "coverage", "about_all": True}
    intent = plan["intent"]

    if intent == "unknown":
        return {"answer": "I couldn't find a saved paper that answers that.",
                "paper_ids": []}
    if intent == "spending":
        if not chosen and not plan["about_all"]:
            return {"answer": "I couldn't find a saved paper about that.", "paper_ids": []}
        text, ids = _spending(papers if plan["about_all"] else chosen, question, today)
        return {"answer": text, "paper_ids": ids}
    if intent == "due" and (plan["about_all"] or len(chosen) > 1):
        # Python picks these, not the AI, so no unpaid bill can be left out.
        chosen = [p for p in papers if p.is_paid is not True
                  and (p.due_date or p.paper_type == PaperType.BILL)]
        chosen.sort(key=lambda p: p.due_date or date.max)
        if not chosen:
            return {"answer": "Nothing saved is waiting to be paid.", "paper_ids": []}
    elif plan["about_all"] and intent == "coverage":
        chosen = sorted((p for p in papers if p.expiry_date and p.expiry_date >= today),
                        key=lambda p: p.expiry_date)
    elif plan["about_all"] and not chosen:
        chosen = papers
    elif intent == "due":
        # A warranty card is never something to pay.
        chosen = [p for p in chosen if p.due_date or p.paper_type != PaperType.WARRANTY]
    if not chosen:
        return {"answer": "I couldn't find a saved paper about that.", "paper_ids": []}

    if intent == "coverage":
        # A receipt and a warranty card can both match. Prefer the one with a date.
        chosen = [p for p in chosen if p.expiry_date] or chosen
        lines = [_coverage(p, today) for p in chosen]
    elif intent == "due":
        lines = [_due(p, today) for p in chosen]
    else:
        lines = [f"**{title_of(p)}** ({p.paper_type.value})" for p in chosen]
    return {"answer": "\n\n".join(lines), "paper_ids": [p.id for p in chosen]}
