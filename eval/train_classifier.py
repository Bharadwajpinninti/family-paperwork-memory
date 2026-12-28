"""Trains the paper-type classifier on the 200 training papers.

Run: uv run python -m eval.train_classifier         (train and check)
     uv run python -m eval.train_classifier test    (final score, no training)
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor

import joblib
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import GroupKFold, cross_val_predict

from app.classifier import MODEL_FILE, build_classifier
from app.ocr import read_text
from eval.make_papers import DATA


def load(folder: str) -> tuple[list[str], list[str], list[dict]]:
    rows = json.loads((DATA / folder / "answers.json").read_text())
    with ProcessPoolExecutor(8) as pool:
        texts = list(pool.map(read_text, [DATA / folder / row["file"] for row in rows]))
    return texts, [row["answers"]["paper_type"] for row in rows], rows


def report(truth: list[str], guesses: list[str], title: str) -> None:
    names = sorted(set(truth))
    print(f"\n{title}: {accuracy_score(truth, guesses):.1%} of {len(truth)}")
    print("rows = truth, columns = guess:", ", ".join(names))
    print(confusion_matrix(truth, guesses, labels=names))


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        texts, truth, rows = load("test")
        guesses = list(joblib.load(MODEL_FILE).predict(texts))
        report(truth, guesses, "Test papers")
        for unseen, title in ((False, "Layouts seen in training"), (True, "Layouts never seen")):
            pick = [i for i, row in enumerate(rows) if row["unseen_layout"] == unseen]
            report([truth[i] for i in pick], [guesses[i] for i in pick], title)
    else:
        texts, truth, rows = load("train")
        # Each round hides one whole layout per type. Testing on a layout the model
        # already knows would only show that it can memorise.
        layouts = [row["layout"][-1] for row in rows]
        guesses = cross_val_predict(build_classifier(), texts, truth, groups=layouts,
                                    cv=GroupKFold(n_splits=3))
        report(truth, list(guesses), "Practice check on hidden layouts")
        MODEL_FILE.parent.mkdir(exist_ok=True)
        joblib.dump(build_classifier().fit(texts, truth), MODEL_FILE)
        print(f"Saved {MODEL_FILE.name}")
