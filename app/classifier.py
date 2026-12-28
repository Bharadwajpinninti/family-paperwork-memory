"""A small model, trained by us, that names the type of paper."""

from functools import lru_cache
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

MODEL_FILE = Path(__file__).parent.parent / "models" / "paper_type.joblib"


def build_classifier() -> Pipeline:
    """Turn text into word scores, then learn which words suit which type."""
    return Pipeline([
        # Only words, no digits: amounts and dates say nothing about the type.
        ("words", TfidfVectorizer(token_pattern=r"[a-z]{3,}", ngram_range=(1, 2),
                                  sublinear_tf=True)),
        ("model", LogisticRegression(max_iter=1000, alpha=0.1)),
    ])


@lru_cache(maxsize=1)
def load_classifier() -> Pipeline | None:
    return joblib.load(MODEL_FILE) if MODEL_FILE.exists() else None


def predict_type(text: str) -> tuple[str, float] | None:
    """Return the type and how sure the model is (0 to 1)."""
    model = load_classifier()
    if model is None or not text.strip():
        return None
    scores = model.predict_proba([text])[0]
    best = scores.argmax()
    return str(model.classes_[best]), float(scores[best])
