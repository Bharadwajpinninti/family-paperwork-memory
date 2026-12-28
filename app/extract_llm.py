"""Asks the local AI (qwen3:8b in Ollama) to read the details from text."""

import json

import ollama
from pydantic import ValidationError

from app.cloud_ai import ask_cloud, online
from app.models import ExtractedPaper
from app.text_tools import find_amounts, find_dates

MODEL = "qwen3:8b"
FIELDS = list(ExtractedPaper.model_fields)

SIMPLE_PROMPT = "Extract the details of this household paper as JSON. Dates as YYYY-MM-DD."

CAREFUL_PROMPT = """You copy details from a household paper into JSON.
The text came from OCR, so it may contain small mistakes.

Rules:
- Only copy what is written. Use null for anything that is not written.
- Never calculate or guess. "Payable within 15 days" is not a due date: use null.
- Dates on the paper are day first (05/03/2026 is 5 March 2026). Write YYYY-MM-DD.

Fields:
- paper_type: "bill" for a regular service such as electricity, water, gas, phone or
  internet; "receipt" for a product bought once, even if it says invoice or bill; "warranty" for a warranty or
  guarantee card; "insurance" for a policy or premium notice; "other" for the rest.
- item: the full name of the main product or service, with its size or model. Leave out
  extras such as delivery or a carry bag.
- shop: the shop, company or organisation that issued the paper.
- amount: the final amount to pay. Not a subtotal, tax, or sum insured.
- purchase_date: the bill, invoice, purchase, issue or policy start date.
- due_date: the last date to pay.
- expiry_date: the last day of the warranty or insurance.
- warranty_months: the warranty length in months (2 years is 24).
- is_paid: true only if the paper says it is paid, false only if it says it is
  unpaid or pending, otherwise null. A due date alone does not mean unpaid."""


def answer_schema() -> dict:
    """The exact JSON shape the AI must return. Any field may be null."""
    text, number = {"type": ["string", "null"]}, {"type": ["number", "null"]}
    fields = {name: text for name in FIELDS}
    fields["paper_type"] = {
        "enum": ["bill", "receipt", "warranty", "insurance", "other", None]}
    fields["amount"] = number
    fields["warranty_months"] = {"type": ["integer", "null"]}
    fields["is_paid"] = {"type": ["boolean", "null"]}
    return {"type": "object", "properties": fields, "required": FIELDS}


def parse_answer(content: str) -> ExtractedPaper:
    """Turn the AI's JSON into our model. A field that makes no sense becomes empty."""
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return ExtractedPaper()
    clean = {}
    for name in FIELDS:
        value = data.get(name)
        if isinstance(value, str) and value.strip().lower() in {"", "null", "none", "n/a"}:
            value = None
        if name == "amount" and isinstance(value, float):
            value = f"{value:.2f}"
        try:
            ExtractedPaper(**{name: value})
        except ValidationError:
            value = None
        clean[name] = value
    return ExtractedPaper(**clean)


def drop_unsupported(paper: ExtractedPaper, text: str) -> ExtractedPaper:
    """Empty any date or amount that is not really in the text.

    This is how "never guess" is enforced: Python checks, we do not just trust
    the AI to follow its instructions.
    """
    dates, amounts = set(find_dates(text)), set(find_amounts(text))
    changes = {
        name: None
        for name in ("purchase_date", "due_date", "expiry_date")
        if getattr(paper, name) not in dates
    }
    if paper.amount not in amounts:
        changes["amount"] = None
    return paper.model_copy(update=changes)


def ask_model(prompt: str, content: str, schema: dict, model: str = MODEL,
              images: list[bytes] | None = None) -> str:
    if online():  # only the public demo
        return ask_cloud(prompt, content, schema)
    message = {"role": "user", "content": content}
    if images:
        message["images"] = images
    options = {"temperature": 0, "num_ctx": 8192}
    client = ollama.Client(host="http://127.0.0.1:11434", timeout=180)
    request = dict(
        model=model, format=schema, options=options,
        messages=[{"role": "system", "content": prompt}, message],
    )
    if model == MODEL:  # answer directly, without a long hidden "thinking" step
        request["think"] = False
    return client.chat(**request).message.content


def extract_simple(text: str) -> ExtractedPaper:
    """Version 1: a one-line prompt. Kept only for the comparison."""
    return parse_answer(ask_model(SIMPLE_PROMPT, text, answer_schema()))


def extract_careful(text: str) -> ExtractedPaper:
    """Version 2: clear rules for each field."""
    return parse_answer(ask_model(CAREFUL_PROMPT, text, answer_schema()))


def extract(text: str) -> ExtractedPaper:
    """The version the app uses: clear rules, then Python checks the answer."""
    if not text.strip():
        return ExtractedPaper()
    return drop_unsupported(extract_careful(text), text)
