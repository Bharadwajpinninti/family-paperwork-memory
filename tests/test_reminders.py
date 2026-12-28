from datetime import date

import pytest

from app import reminders
from app.db import connect, save_paper
from app.models import ConfirmedPaper
from app.reminders import SETTINGS, send_reminders


@pytest.fixture
def conn(tmp_path):
    connection = connect(tmp_path / "test.db")
    save_paper(connection, ConfirmedPaper(
        paper_type="bill", shop="Dummy Power", due_date=date(2027, 1, 5), due_date_source="written"))
    yield connection
    connection.close()


@pytest.fixture
def outbox(monkeypatch):
    """A pretend mail server, so the tests never send a real email."""
    for name in SETTINGS:
        monkeypatch.setenv(name, "25" if name == "SMTP_PORT" else "test@example.com")
    sent = []

    class FakeSMTP:
        fail = False
        def __init__(self, *_, **__): pass
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def starttls(self): pass
        def login(self, *_): pass
        def send_message(self, message):
            if self.fail:
                raise OSError("no internet")
            sent.append(message)

    monkeypatch.setattr(reminders.smtplib, "SMTP", FakeSMTP)
    sent_server = FakeSMTP
    return sent, sent_server


def test_mails_once_a_week_before_and_once_a_day_before(conn, outbox):
    sent, _ = outbox
    counts = [send_reminders(conn, date(2026, 12, 20)), send_reminders(conn, date(2026, 12, 30)),
              send_reminders(conn, date(2026, 12, 31)), send_reminders(conn, date(2027, 1, 4)),
              send_reminders(conn, date(2027, 1, 5))]
    assert counts == [0, 1, 0, 1, 0]
    assert "Dummy Power" in sent[0].get_content()


def test_failed_email_is_tried_again(conn, outbox):
    _, server = outbox
    server.fail = True
    with pytest.raises(OSError):
        send_reminders(conn, date(2027, 1, 1))
    server.fail = False
    assert send_reminders(conn, date(2027, 1, 1)) == 1


def test_does_nothing_without_settings(conn, monkeypatch):
    for name in SETTINGS:
        monkeypatch.delenv(name, raising=False)
    assert send_reminders(conn, date(2027, 1, 1)) == 0
