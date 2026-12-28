import json
from datetime import date
from decimal import Decimal

from app.extract_llm import drop_unsupported, parse_answer
from app.extract_rules import extract_with_rules
from app.models import ExtractedPaper


def test_bad_field_is_emptied_and_the_rest_is_kept():
    paper = parse_answer(json.dumps(
        {"shop": "Dummy Store", "due_date": "soon", "amount": -5, "item": "null"}))
    assert paper == ExtractedPaper(shop="Dummy Store")


def test_broken_json_gives_an_empty_paper():
    assert parse_answer("not json") == ExtractedPaper()


def test_values_the_ai_made_up_are_dropped():
    text = "Date: 10/01/2026  Total Rs. 1,200.00  Payable within 15 days"
    guessed = ExtractedPaper(purchase_date=date(2026, 1, 10), due_date=date(2026, 1, 25),
                             amount=Decimal("1300"))
    assert drop_unsupported(guessed, text) == ExtractedPaper(purchase_date=date(2026, 1, 10))


def test_supported_values_are_kept():
    text = "Date: 10/01/2026  Total Rs. 1,200.00"
    paper = ExtractedPaper(purchase_date=date(2026, 1, 10), amount=Decimal("1200"))
    assert drop_unsupported(paper, text) == paper


def test_rules_read_a_simple_bill():
    paper = extract_with_rules(
        "Dummy Power Co\nElectricity bill\nBill date: 01/12/2026\nDue date: 15/12/2026\nTotal: Rs. 900.00")
    assert (paper.paper_type, paper.shop) == ("bill", "Dummy Power Co")
    assert (paper.due_date, paper.amount) == (date(2026, 12, 15), Decimal("900.00"))
