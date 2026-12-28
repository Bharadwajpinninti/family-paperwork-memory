"""The online demo only: asks an AI on Groq's servers instead of the local one.

The private Mac version never uses this file's web requests. They only happen when
PAPERWORK_ONLINE is 1, which online/demo.py sets.
"""

import logging
import os
import threading
import time
from datetime import date

import httpx

URL = "https://api.groq.com/openai/v1/chat/completions"
CLOUD_MODEL = "qwen/qwen3.8-27b"
DAILY_LIMIT = 90  # Groq's free plan allows 100 requests a day
LONGEST_WAIT = 15  # seconds

log = logging.getLogger("uvicorn.error")
_lock = threading.Lock()
_used = {"day": None, "count": 0}


class AIProblem(Exception):
    """The cloud AI can't answer now. The message is safe to show to the user."""


def online() -> bool:
    return os.getenv("PAPERWORK_ONLINE") == "1"


def count_request() -> None:
    """Stop before the free daily limit is reached."""
    with _lock:
        if _used["day"] != date.today():
            _used.update(day=date.today(), count=0)
        if _used["count"] >= DAILY_LIMIT:
            raise AIProblem("The demo has used its free AI requests for today.")
        _used["count"] += 1


def strict(schema: dict) -> dict:
    """Groq needs a type for every field, and "no extra fields" said clearly."""
    schema = dict(schema)
    if "enum" in schema and "type" not in schema:
        names = {str: "string", int: "integer", type(None): "null"}
        kinds = sorted({names[type(value)] for value in schema["enum"]})
        schema["type"] = kinds[0] if len(kinds) == 1 else kinds
    if "items" in schema:
        schema["items"] = strict(schema["items"])
    if "properties" in schema:
        schema["properties"] = {k: strict(v) for k, v in schema["properties"].items()}
        schema["additionalProperties"] = False
    return schema


def ask_cloud(prompt: str, content: str, schema: dict) -> str:
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise AIProblem("The demo's AI key is missing.")
    count_request()
    body = {
        "model": CLOUD_MODEL,
        "temperature": 0,
        "reasoning_effort": "none",
        "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": content}],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "answer", "strict": True, "schema": strict(schema)}},
    }
    try:
        for attempt in range(2):
            response = httpx.post(URL, json=body, timeout=60,
                                  headers={"Authorization": f"Bearer {key}"})
            wait = float(response.headers.get("retry-after") or 5)
            if response.status_code != 429 or attempt or wait > LONGEST_WAIT:
                break
            time.sleep(wait)
        if response.status_code == 429:
            raise AIProblem("The demo's free AI is busy. Please wait a minute and try again.")
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
    except httpx.HTTPStatusError as error:
        log.error("Groq answered %s: %s", response.status_code, response.text[:300])
        raise AIProblem("The demo's AI isn't working right now.") from error
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as error:
        log.error("Groq request failed: %s", type(error).__name__)
        raise AIProblem("The demo's AI isn't working right now.") from error
