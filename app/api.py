"""The app's back end. The screens (ui.py) talk to it over local web requests."""

import logging
import os
import tempfile
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import db
from app.models import ConfirmedPaper, PaperType, StoredPaper
from app.ocr import ALLOWED_TYPES
from app.overview import monthly_spending, upcoming
from app.questions import answer
from app.reader import read_paper
from app.reminders import email_is_set_up, send_reminders

load_dotenv()
log = logging.getLogger("uvicorn.error")

DATA_DIR = Path(os.getenv("PAPERWORK_DATA", "private_data"))
MAX_FILE_SIZE = 15 * 1024 * 1024


def run_reminders() -> None:
    conn = db.connect(DATA_DIR / "papers.db")
    try:
        if count := send_reminders(conn, date.today()):
            log.info("Sent a reminder email about %s papers", count)
    except Exception:  # a mail problem must never stop the app
        log.exception("Could not send reminders")
    finally:
        conn.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    scheduler = BackgroundScheduler()
    if email_is_set_up():
        # Check now, in case the Mac was asleep this morning, then daily at 9.
        scheduler.add_job(run_reminders, "date", run_date=datetime.now(),
                          misfire_grace_time=None)
        scheduler.add_job(run_reminders, "cron", hour=9, misfire_grace_time=None)
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="Family Paperwork Memory", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])


@app.middleware("http")
async def block_other_websites(request: Request, call_next):
    """A web page open in the browser must not be able to use this private API."""
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse({"detail": "Not allowed"}, status_code=403)
    return await call_next(request)


def get_conn():
    conn = db.connect(DATA_DIR / "papers.db")
    try:
        yield conn
    finally:
        conn.close()


Conn = Annotated[db.sqlite3.Connection, Depends(get_conn)]


def check_file(file: UploadFile) -> tuple[bytes, str]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_TYPES:
        raise HTTPException(415, "Please use a JPG, PNG or PDF file")
    content = file.file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, "This file is larger than 15 MB")
    if not content:
        raise HTTPException(422, "This file is empty")
    return content, suffix


def find_paper(conn, paper_id: int) -> StoredPaper:
    paper = db.get_paper(conn, paper_id)
    if paper is None:
        raise HTTPException(404, "Paper not found")
    return paper


@app.post("/read")
def read(file: Annotated[UploadFile, File()]):
    """Read a file and return the details. Nothing is saved here."""
    content, suffix = check_file(file)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"upload{suffix}"
        path.write_bytes(content)
        try:
            return read_paper(path)
        except Exception as error:
            log.exception("Could not read a file")
            raise HTTPException(422, "This file could not be opened") from error


@app.post("/papers", status_code=201)
def create(conn: Conn, paper: Annotated[str, Form()],
           file: Annotated[UploadFile | None, File()] = None) -> StoredPaper:
    """Save details the user has confirmed, together with the original file."""
    try:
        confirmed = ConfirmedPaper.model_validate_json(paper)
    except ValidationError as error:
        raise HTTPException(422, error.errors(include_url=False, include_context=False)) from error

    saved_path = None
    name = None
    if file is not None:
        content, suffix = check_file(file)
        name = f"{uuid4().hex}{suffix}"  # never trust a file name from outside
        saved_path = DATA_DIR / "files" / name
        saved_path.parent.mkdir(parents=True, exist_ok=True)
        saved_path.write_bytes(content)
    try:
        paper_id = db.save_paper(conn, confirmed.model_copy(update={"original_file": name}))
    except Exception:
        if saved_path:
            saved_path.unlink(missing_ok=True)
        raise
    return find_paper(conn, paper_id)


@app.get("/papers")
def list_all(conn: Conn, search: str = "", paper_type: PaperType | None = None) -> list[StoredPaper]:
    return db.list_papers(conn, search, paper_type)


@app.get("/papers/{paper_id}")
def get_one(conn: Conn, paper_id: int) -> StoredPaper:
    return find_paper(conn, paper_id)


@app.get("/papers/{paper_id}/file")
def original_file(conn: Conn, paper_id: int):
    name = find_paper(conn, paper_id).original_file
    path = DATA_DIR / "files" / (name or "")
    if not name or not path.is_file():
        raise HTTPException(404, "No original file for this paper")
    return FileResponse(path, headers={"X-Content-Type-Options": "nosniff"})


@app.put("/papers/{paper_id}")
def edit(conn: Conn, paper_id: int, paper: ConfirmedPaper) -> StoredPaper:
    if not db.update_paper(conn, paper_id, paper):
        raise HTTPException(404, "Paper not found")
    return find_paper(conn, paper_id)


class Paid(BaseModel):
    is_paid: bool


@app.patch("/papers/{paper_id}/paid")
def mark_paid(conn: Conn, paper_id: int, body: Paid) -> StoredPaper:
    if not db.set_paid(conn, paper_id, body.is_paid):
        raise HTTPException(404, "Paper not found")
    return find_paper(conn, paper_id)


@app.delete("/papers/{paper_id}", status_code=204)
def delete(conn: Conn, paper_id: int) -> None:
    paper = find_paper(conn, paper_id)
    db.delete_paper(conn, paper_id)
    if paper.original_file:
        (DATA_DIR / "files" / paper.original_file).unlink(missing_ok=True)


@app.get("/upcoming")
def coming_up(conn: Conn, days: Annotated[int, Field(ge=0, le=3650)] = 30):
    return upcoming(db.list_papers(conn), date.today(), days)


@app.get("/spending")
def spending(conn: Conn):
    return monthly_spending(db.list_papers(conn))


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@app.post("/ask")
def ask(conn: Conn, body: Question) -> dict:
    try:
        return answer(body.question, db.list_papers(conn), date.today())
    except Exception as error:
        log.exception("Could not answer a question")
        raise HTTPException(503, "The AI couldn't answer. Is Ollama running?") from error


@app.get("/status")
def status() -> dict:
    return {"email_reminders": email_is_set_up()}
