"""Saves and loads papers using SQLite, a database in a single local file."""

import sqlite3
from decimal import Decimal
from pathlib import Path

from app.models import ConfirmedPaper, StoredPaper

DEFAULT_DB = Path("private_data/papers.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS papers (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_type           TEXT NOT NULL,
    item                 TEXT,
    shop                 TEXT,
    amount_paise         INTEGER,
    purchase_date        TEXT,
    purchase_date_source TEXT,
    due_date             TEXT,
    due_date_source      TEXT,
    expiry_date          TEXT,
    expiry_date_source   TEXT,
    warranty_months      INTEGER,
    is_paid              INTEGER,
    original_file        TEXT,
    created_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS reminders_sent (
    paper_id   INTEGER NOT NULL,
    kind       TEXT NOT NULL,
    event_date TEXT NOT NULL,
    stage      TEXT NOT NULL,
    PRIMARY KEY (paper_id, kind, event_date, stage)
);
"""


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    """Open the database, creating the tables the first time."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    # FastAPI may open and use a connection in different threads. That is safe
    # here because every request gets its own connection.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # lets us write row["shop"], not row[3]
    conn.executescript(SCHEMA)
    return conn


def _to_row(paper: ConfirmedPaper) -> dict:
    if not isinstance(paper, ConfirmedPaper):
        raise TypeError("Only a ConfirmedPaper can be saved")
    row = paper.model_dump(mode="json", exclude={"amount", "id"})
    # Whole paise avoid rounding errors: 499.99 rupees becomes 49999.
    row["amount_paise"] = None if paper.amount is None else int(paper.amount * 100)
    return row


def _to_paper(row: sqlite3.Row) -> StoredPaper:
    data = dict(row)
    del data["created_at"]
    paise = data.pop("amount_paise")
    data["amount"] = None if paise is None else Decimal(paise) / 100
    return StoredPaper(**data)


def save_paper(conn: sqlite3.Connection, paper: ConfirmedPaper) -> int:
    """Save a confirmed paper and return its new id."""
    row = _to_row(paper)
    # Column names come from our model, never from the user. Values go in through
    # placeholders, so text typed by a user can never run as SQL.
    columns = ", ".join(row)
    placeholders = ", ".join(f":{name}" for name in row)
    with conn:  # commits on success, undoes everything on error
        cursor = conn.execute(
            f"INSERT INTO papers ({columns}) VALUES ({placeholders})", row
        )
    return cursor.lastrowid


def get_paper(conn: sqlite3.Connection, paper_id: int) -> StoredPaper | None:
    """Load one paper, or None if that id does not exist."""
    row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
    return None if row is None else _to_paper(row)


def list_papers(
    conn: sqlite3.Connection, search: str = "", paper_type: str | None = None
) -> list[StoredPaper]:
    """List papers, newest first. Every search word must be in the item or shop."""
    sql, values = "SELECT * FROM papers WHERE 1 = 1", []
    for word in search.split():
        # instr looks for plain text, so % and _ have no special meaning.
        sql += (
            " AND instr(lower(coalesce(item, '') || ' ' || coalesce(shop, '')"
            " || ' ' || paper_type), lower(?)) > 0"
        )
        values.append(word)
    if paper_type:
        sql += " AND paper_type = ?"
        values.append(paper_type)
    rows = conn.execute(sql + " ORDER BY id DESC", values).fetchall()
    return [_to_paper(row) for row in rows]


def update_paper(conn: sqlite3.Connection, paper_id: int, paper: ConfirmedPaper) -> bool:
    """Replace the details of a paper. The original file is kept."""
    row = _to_row(paper)
    del row["original_file"]
    changes = ", ".join(f"{name} = :{name}" for name in row)
    with conn:
        cursor = conn.execute(
            f"UPDATE papers SET {changes} WHERE id = :id", row | {"id": paper_id}
        )
    return cursor.rowcount == 1


def set_paid(conn: sqlite3.Connection, paper_id: int, is_paid: bool) -> bool:
    with conn:
        cursor = conn.execute(
            "UPDATE papers SET is_paid = ? WHERE id = ?", (is_paid, paper_id)
        )
    return cursor.rowcount == 1


def delete_paper(conn: sqlite3.Connection, paper_id: int) -> bool:
    with conn:
        conn.execute("DELETE FROM reminders_sent WHERE paper_id = ?", (paper_id,))
        cursor = conn.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
    return cursor.rowcount == 1
