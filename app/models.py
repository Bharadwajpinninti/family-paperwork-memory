"""The shape of our data.

ExtractedPaper = what the AI read. Anything may be empty. Never saved.
ConfirmedPaper = what the user checked. The only thing the database accepts.
StoredPaper    = a confirmed paper that is in the database, so it has an id.
"""

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PaperType(StrEnum):
    BILL = "bill"
    RECEIPT = "receipt"
    WARRANTY = "warranty"
    INSURANCE = "insurance"
    OTHER = "other"


class DateSource(StrEnum):
    WRITTEN = "written"        # printed on the paper
    CALCULATED = "calculated"  # worked out by Python
    USER = "user"              # typed in by the user


class PaperFields(BaseModel):
    """Fields shared by both models. None means "not known"."""

    model_config = ConfigDict(extra="forbid")

    paper_type: PaperType | None = None
    item: str | None = None
    shop: str | None = None
    amount: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    purchase_date: date | None = None  # also the bill date
    due_date: date | None = None
    expiry_date: date | None = None  # warranty or insurance end date
    warranty_months: int | None = Field(default=None, gt=0)
    is_paid: bool | None = None


class ExtractedPaper(PaperFields):
    """The AI's reading. It has no date sources: the AI does not calculate."""


class ConfirmedPaper(PaperFields):
    """Details the user has checked. Type is required, other gaps are allowed."""

    paper_type: PaperType
    purchase_date_source: DateSource | None = None
    due_date_source: DateSource | None = None
    expiry_date_source: DateSource | None = None
    original_file: str | None = None

    @model_validator(mode="after")
    def every_date_has_a_source(self) -> "ConfirmedPaper":
        for name in ("purchase_date", "due_date", "expiry_date"):
            has_date = getattr(self, name) is not None
            has_source = getattr(self, f"{name}_source") is not None
            if has_date != has_source:
                raise ValueError(f"{name} and {name}_source must be given together")
        return self


class StoredPaper(ConfirmedPaper):
    """A confirmed paper loaded from the database."""

    id: int
