from datetime import date

import pytest
from pydantic import ValidationError

from app.models import ConfirmedPaper, ExtractedPaper


def test_ai_reading_can_be_completely_empty():
    assert all(value is None for value in ExtractedPaper().model_dump().values())


def test_confirmed_paper_needs_a_type():
    with pytest.raises(ValidationError):
        ConfirmedPaper(shop="Dummy Store")


def test_negative_amount_is_rejected():
    with pytest.raises(ValidationError):
        ExtractedPaper(amount="-5")


def test_date_without_a_source_is_rejected():
    with pytest.raises(ValidationError, match="due_date"):
        ConfirmedPaper(paper_type="bill", due_date=date(2027, 1, 5))


def test_source_without_a_date_is_rejected():
    with pytest.raises(ValidationError, match="expiry_date"):
        ConfirmedPaper(paper_type="warranty", expiry_date_source="calculated")
