"""The AI's part is replaced by a fixed plan, so these test only our own logic."""

from datetime import date

import pytest

from app import questions
from tests.test_review_overview import TODAY, paper


@pytest.fixture
def ask(monkeypatch):
    def run(papers, question="?", **plan):
        full = {"intent": "find", "paper_ids": [], "about_all": False} | plan
        monkeypatch.setattr(questions, "understand", lambda *_: full)
        return questions.answer(question, papers, TODAY)
    return run


def test_active_and_ended_warranty(ask):
    active = paper(1, "warranty", item="Fridge", expiry_date=date(2027, 1, 10))
    ended = paper(2, "warranty", item="Mixer", expiry_date=date(2026, 1, 10))
    assert "Still covered" in ask([active, ended], intent="coverage", paper_ids=[1])["answer"]
    assert "No longer covered" in ask([active, ended], intent="coverage", paper_ids=[2])["answer"]


def test_unknown_expiry_is_not_guessed(ask):
    result = ask([paper(1, "warranty", item="Fridge")], intent="coverage", paper_ids=[1])
    assert "I don't know" in result["answer"]


def test_no_match_says_so(ask):
    result = ask([paper(1, item="Fridge")], intent="coverage")
    assert result == {"answer": "I couldn't find a saved paper about that.", "paper_ids": []}


def test_due_leaves_out_paid_bills(ask):
    papers = [paper(1, due_date=date(2026, 12, 20)), paper(2, due_date=date(2027, 1, 1), is_paid=True)]
    result = ask(papers, intent="due", about_all=True)
    assert result["paper_ids"] == [1] and "overdue" in result["answer"]


def test_spending_last_month(ask):
    papers = [paper(1, amount="100", purchase_date=date(2026, 11, 5)),
              paper(2, amount="900", purchase_date=date(2026, 12, 5))]
    result = ask(papers, "How much last month?", intent="spending", about_all=True)
    assert "Rs. 100.00" in result["answer"] and result["paper_ids"] == [1]


def test_all_dues_include_undated_bills_but_not_warranties(ask):
    papers = [paper(1), paper(2, "warranty"), paper(3, due_date=date(2027, 1, 1))]
    # Even if the AI picks the wrong papers, Python's own list is used.
    assert ask(papers, intent="due", about_all=True, paper_ids=[2])["paper_ids"] == [3, 1]


@pytest.mark.parametrize(("question", "expected"), [
    ("How much did I spend last month?", (2026, 11)),
    ("spending this month", (2026, 12)),
    ("How much in March?", (2026, 3)),
    ("How much in March 2025?", (2025, 3)),
    ("What did I spend last year", (2025, None)),
    ("What may I have spent?", None),
    ("total spending", None),
])
def test_python_finds_the_period(question, expected):
    assert questions.find_period(question, TODAY) == expected


def test_last_month_in_january():
    assert questions.find_period("last month", date(2027, 1, 3)) == (2026, 12)


def test_expiring_soon_lists_all_in_order(ask):
    papers = [paper(1, "warranty", expiry_date=date(2027, 5, 1)),
              paper(2, "insurance", expiry_date=date(2027, 1, 27)),
              paper(3, "warranty", expiry_date=date(2026, 1, 1))]
    assert ask(papers, "What expires soon?", paper_ids=[1])["paper_ids"] == [2, 1]
