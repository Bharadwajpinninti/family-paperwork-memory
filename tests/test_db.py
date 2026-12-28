from datetime import date
from decimal import Decimal

import pytest

from app.db import connect, get_paper, save_paper
from app.models import ConfirmedPaper, ExtractedPaper


@pytest.fixture
def conn(tmp_path):
    connection = connect(tmp_path / "test.db")
    yield connection
    connection.close()


def test_saved_paper_comes_back_unchanged(conn):
    paper = ConfirmedPaper(
        paper_type="warranty",
        item="Fridge",
        shop="Dummy Electronics",
        amount=Decimal("32499.99"),
        purchase_date=date(2026, 1, 10),
        purchase_date_source="written",
        expiry_date=date(2027, 1, 10),
        expiry_date_source="calculated",
        warranty_months=12,
        is_paid=True,
        original_file="fridge.pdf",
    )
    loaded = get_paper(conn, save_paper(conn, paper))
    assert loaded.model_dump(exclude={"id"}) == paper.model_dump()


def test_skipped_details_stay_empty(conn):
    paper = ConfirmedPaper(paper_type="bill")
    loaded = get_paper(conn, save_paper(conn, paper))
    assert loaded.model_dump(exclude={"id"}) == paper.model_dump()
    assert loaded.is_paid is None  # unknown is not the same as unpaid


def test_unconfirmed_ai_reading_cannot_be_saved(conn):
    with pytest.raises(TypeError):
        save_paper(conn, ExtractedPaper(paper_type="bill"))
    assert conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0] == 0


def test_sql_in_text_is_stored_as_plain_text(conn):
    nasty = "x'); DROP TABLE papers; --"
    paper_id = save_paper(conn, ConfirmedPaper(paper_type="bill", shop=nasty))
    assert get_paper(conn, paper_id).shop == nasty


def test_unknown_id_returns_none(conn):
    assert get_paper(conn, 999) is None
