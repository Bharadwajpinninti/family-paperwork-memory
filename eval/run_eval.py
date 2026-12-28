"""Measures each way of reading papers.

Run: uv run python -m eval.run_eval dev   (practice papers)
     uv run python -m eval.run_eval test  (final score)
"""

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import cache
from pathlib import Path

from app import extract_llm
from app.extract_llm import extract, extract_careful, extract_simple
from app.extract_rules import extract_with_rules
from app.ocr import load_pages, ocr_image, read_text
from app.reader import read_details
from eval.make_papers import DATA
from eval.score import outcome, score, skip

RESULTS = Path("eval/results")

# Versions 4 to 6 start from the same AI answer, so ask the AI only once.
extract_llm.extract_careful = extract_careful = cache(extract_careful)


def plain_text(path: Path) -> str:
    """OCR without our image cleaning, to see how much the cleaning helps."""
    return "\n".join(ocr_image(page, clean=False) for page in load_pages(path))


# name: (how to get the text, how to get the details)
SYSTEMS = {
    "1 rules, plain OCR": (plain_text, extract_with_rules),
    "2 rules, better OCR": (read_text, extract_with_rules),
    "3 AI, simple prompt": (read_text, extract_simple),
    "4 AI, careful prompt": (read_text, extract_careful),
    "5 AI, careful prompt + Python check": (read_text, extract),
    "6 same + our classifier (the app)": (read_text, read_details),
}


def run(folder: str, names: list[str]) -> dict:
    rows = json.loads((DATA / folder / "answers.json").read_text())
    paths = [DATA / folder / row["file"] for row in rows]
    results, texts = {}, {}
    for name in names:
        reader, extractor = SYSTEMS[name]
        if reader not in texts:
            with ProcessPoolExecutor(8) as pool:
                texts[reader] = list(pool.map(reader, paths))
        start = time.time()
        with ThreadPoolExecutor(4) as pool:
            got = [paper.model_dump(mode="json") for paper in pool.map(extractor, texts[reader])]
        seconds = (time.time() - start) / len(rows)  # near 0 when the answer was reused
        joined = [row | {"got": answer, "text": text}
                  for row, answer, text in zip(rows, got, texts[reader], strict=True)]
        results[name] = {"rows": joined, "seconds_per_paper": round(seconds, 2)}
        print(f"{name}: {score(joined)['ALL']['accuracy']:.1%} ({seconds:.1f}s each)", flush=True)
    return results


def failures(rows: list[dict]) -> list[dict]:
    return [
        {"file": row["file"], "look": row["look"], "layout": row["layout"], "field": field,
         "problem": outcome(field, row["answers"][field], row["got"][field]),
         "truth": row["answers"][field], "got": row["got"][field]}
        for row in rows for field in row["got"]
        if not skip(field, row["answers"])
        and outcome(field, row["answers"][field], row["got"][field]) != "correct"
    ]


def markdown(results: dict) -> str:
    names = list(results)
    tables = {name: score(results[name]["rows"]) for name in names}
    lines = ["| Field | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    for field in tables[names[0]]:
        cells = [f"{tables[name][field]['accuracy']:.0%}" for name in names]
        lines.append(f"| {field} | " + " | ".join(cells) + " |")
    for problem in ("wrong", "missed", "invented"):
        cells = [str(tables[name]["ALL"][problem]) for name in names]
        lines.append(f"| *values {problem}* | " + " | ".join(cells) + " |")

    lines += ["", "| Papers | Count | " + " | ".join(names) + " |", "|---" * (len(names) + 2) + "|"]
    groups = {f"look: {look}": (lambda r, look=look: r["look"] == look)
              for look in ("clean", "photo", "hard", "pdf")}
    groups |= {"layouts seen in practice": lambda r: not r["unseen_layout"],
               "layouts never seen": lambda r: r["unseen_layout"]}
    for label, test in groups.items():
        parts = [[r for r in results[name]["rows"] if test(r)] for name in names]
        if parts[0]:
            cells = [f"{score(part)['ALL']['accuracy']:.0%}" for part in parts]
            lines.append(f"| {label} | {len(parts[0])} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else "dev"
    wanted = sys.argv[2] if len(sys.argv) > 2 else ""  # for example 45
    names = [name for name in SYSTEMS if not wanted or name[0] in wanted]
    results = run(folder, names)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{folder}.md").write_text(markdown(results))
    last = results[names[-1]]["rows"]
    (RESULTS / f"{folder}_failures.json").write_text(json.dumps(failures(last), indent=1, ensure_ascii=False))
    (RESULTS / f"{folder}_rows.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))
    print(markdown(results))
