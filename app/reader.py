"""Joins the steps: file -> words -> details."""

from pathlib import Path

import ollama

from app.classifier import predict_type
from app.cloud_ai import AIProblem
from app.extract_llm import extract
from app.models import ExtractedPaper, PaperType
from app.ocr import read_text


SURE_ENOUGH = 0.6


def read_details(text: str) -> ExtractedPaper:
    """The AI reads the details. Our own classifier names the type if it is sure."""
    details = extract(text)
    guess = predict_type(text)
    if guess and guess[1] >= SURE_ENOUGH:
        details = details.model_copy(update={"paper_type": PaperType(guess[0])})
    return details


def read_paper(path: Path) -> dict:
    """Read a file. If the AI is not running, the user can still type the details."""
    text = read_text(path)
    details, problem = ExtractedPaper(), None
    if not text.strip():
        problem = "I couldn't find any words in this file. Try a clearer photo."
    else:
        try:
            details = read_details(text)
        except AIProblem as error:
            problem = f"{error} You can still fill in the details yourself."
        except (ConnectionError, ollama.ResponseError, ollama.RequestError, OSError):
            problem = "The AI (Ollama) isn't running, so please fill in the details yourself."

    guess = predict_type(text)
    return {
        "details": details,
        "text": text,
        "problem": problem,
        "type_guess": guess[0] if guess else None,
        "type_confidence": guess[1] if guess else None,
    }
