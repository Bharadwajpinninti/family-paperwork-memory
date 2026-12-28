"""Compares an answer with the truth, one field at a time."""

import re
from difflib import SequenceMatcher

from app.extract_llm import FIELDS

TEXT_FIELDS = {"shop", "item"}


def tidy(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9.]+", text.lower()))


def is_correct(field: str, truth, answer) -> bool:
    """Dates, amounts, months, type and paid must match exactly.

    Shop and item may differ slightly ("Washing Machine 7 kg"), so 85% alike is
    enough, and so is the full name with a few extra words around it.
    """
    if truth is None or answer is None:
        return truth is None and answer is None
    if field == "amount":
        return float(truth) == float(answer)
    if field in TEXT_FIELDS:
        a, b = tidy(truth), tidy(answer)
        if not b:
            return False
        inside = f" {a} " in f" {b} " and len(b) <= len(a) + 15
        return inside or SequenceMatcher(None, a, b).ratio() >= 0.85
    return truth == answer


def outcome(field: str, truth, answer) -> str:
    if is_correct(field, truth, answer):
        return "correct"
    if truth is None:
        return "invented"  # the paper does not say this
    return "missed" if answer is None else "wrong"


def skip(field: str, truth: dict) -> bool:
    # A school notice has no "item", and what counts as one is a matter of opinion.
    return field == "item" and truth["paper_type"] == "other"


def score(rows: list[dict]) -> dict:
    """rows: [{"answers": truth, "got": answer}]. Return counts for each field."""
    table = {}
    for field in FIELDS:
        counts = {"correct": 0, "wrong": 0, "missed": 0, "invented": 0}
        for row in rows:
            if not skip(field, row["answers"]):
                counts[outcome(field, row["answers"][field], row["got"][field])] += 1
        table[field] = counts | {"accuracy": counts["correct"] / sum(counts.values())}
    total = {key: sum(row[key] for row in table.values())
             for key in ("correct", "wrong", "missed", "invented")}
    table["ALL"] = total | {"accuracy": total["correct"] / sum(total.values())}
    return table
