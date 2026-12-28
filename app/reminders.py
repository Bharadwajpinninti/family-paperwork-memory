"""Sends reminder emails. Does nothing until the email settings are in .env."""

import os
import smtplib
import sqlite3
from datetime import date
from email.message import EmailMessage

from app.db import list_papers
from app.overview import Event, upcoming

SETTINGS = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "REMIND_TO")
FIRST_NOTICE_DAYS = 7
LAST_NOTICE_DAYS = 1


def email_is_set_up() -> bool:
    return all(os.getenv(name) for name in SETTINGS)


def stage_of(event: Event) -> str:
    """Each event is mailed at most twice: a week before and a day before."""
    return "last" if event.days_left <= LAST_NOTICE_DAYS else "first"


def new_reminders(conn: sqlite3.Connection, today: date) -> list[Event]:
    """Events within a week that have not been mailed at this stage yet."""
    sent = {tuple(row) for row in conn.execute("SELECT * FROM reminders_sent")}
    return [
        event for event in upcoming(list_papers(conn), today, FIRST_NOTICE_DAYS)
        if (event.paper_id, event.kind, event.event_date.isoformat(), stage_of(event))
        not in sent
    ]


def write_email(events: list[Event]) -> EmailMessage:
    lines = []
    for event in events:
        verb = "is due" if event.kind == "due" else "expires"
        when = f"{event.days_left} days left" if event.days_left >= 0 else "OVERDUE"
        money = f", Rs. {event.amount:,.2f}" if event.amount is not None else ""
        lines.append(f"- {event.title}{money}: {verb} on {event.event_date:%d %b %Y} ({when})")
    message = EmailMessage()
    message["Subject"] = f"Paperwork reminder: {len(events)} coming up"
    message["From"] = os.environ["SMTP_USER"]
    message["To"] = os.environ["REMIND_TO"]
    message.set_content("\n".join(lines))
    return message


def send_reminders(conn: sqlite3.Connection, today: date) -> int:
    """Send one email with all new reminders. Return how many it contained."""
    if not email_is_set_up():
        return 0
    events = new_reminders(conn, today)
    if not events:
        return 0
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"]), timeout=30) as smtp:
        smtp.starttls()
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(write_email(events))
    # Recorded only after sending worked, so a failed email is tried again.
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO reminders_sent VALUES (?, ?, ?, ?)",
            [(e.paper_id, e.kind, e.event_date.isoformat(), stage_of(e)) for e in events],
        )
    return len(events)
