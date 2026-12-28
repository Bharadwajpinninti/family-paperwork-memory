"""Compares the app (OCR + text AI) with a vision AI that looks at the picture itself.

Run: uv run python -m eval.run_vision dev   (practice papers)
     uv run python -m eval.run_vision test  (final score)
Needs: ollama pull qwen3-vl:8b
"""

import io
import json
import sys
import time
from pathlib import Path

from app.extract_llm import CAREFUL_PROMPT, answer_schema, ask_model, parse_answer
from app.models import ExtractedPaper
from app.ocr import load_pages
from eval.make_papers import DATA
from eval.run_eval import RESULTS, failures, markdown

# This model always "thinks" before it answers and cannot be told not to. That makes
# it slow, and may make it more accurate than a direct answer would be.
VISION_MODEL = "qwen3-vl:8b"
# The same rules as the app, so only the way of reading differs.
PROMPT = CAREFUL_PROMPT.replace(
    "The text came from OCR, so it may contain small mistakes.",
    "You are given a photo or scan of the paper.",
)
MAX_SIDE = 1600  # larger pictures are slower and need more memory


def extract_from_picture(path: Path) -> ExtractedPaper:
    pictures = []
    for page in load_pages(path):
        page.thumbnail((MAX_SIDE, MAX_SIDE))
        buffer = io.BytesIO()
        page.save(buffer, "PNG")
        pictures.append(buffer.getvalue())
    return parse_answer(ask_model(PROMPT, "Read this paper.", answer_schema(),
                                  model=VISION_MODEL, images=pictures))


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else "dev"
    rows = json.loads((DATA / folder / "answers.json").read_text())
    start, joined = time.time(), []
    for number, row in enumerate(rows, start=1):
        got = extract_from_picture(DATA / folder / row["file"]).model_dump(mode="json")
        joined.append(row | {"got": got})
        print(f"{number}/{len(rows)} after {time.time() - start:.0f}s", flush=True)
    seconds = (time.time() - start) / len(rows)
    table = markdown({f"vision AI ({VISION_MODEL})": {"rows": joined}})
    table += f"\n{seconds:.1f} seconds per paper, one at a time.\n"
    (RESULTS / f"{folder}_vision.md").write_text(table)
    (RESULTS / f"{folder}_vision_failures.json").write_text(
        json.dumps(failures(joined), indent=1, ensure_ascii=False))
    print(table)
