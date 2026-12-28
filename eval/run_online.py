"""Measures the online demo's AI (Groq) on the same papers as the Mac version.

Run: uv run python -m eval.run_online dev   (20 practice papers, about 4 minutes)
     uv run python -m eval.run_online test  (final score, about 10 minutes)
Needs GROQ_API_KEY in .env. Each paper uses one of the 100 free requests a day.
"""

import json
import os
import sys
import time

from dotenv import load_dotenv

from app.ocr import read_text
from app.reader import read_details
from eval.make_papers import DATA
from eval.run_eval import RESULTS, failures, markdown

PAUSE = 11  # seconds, to stay under Groq's free limit of 8,000 tokens a minute

if __name__ == "__main__":
    load_dotenv()
    os.environ["PAPERWORK_ONLINE"] = "1"
    folder = sys.argv[1] if len(sys.argv) > 1 else "dev"
    rows = json.loads((DATA / folder / "answers.json").read_text())
    done = []
    for row in rows:
        start = time.time()
        text = read_text(DATA / folder / row["file"])
        # An error stops the run, so a missing answer is never counted as a real one.
        done.append(row | {"got": read_details(text).model_dump(mode="json"), "text": text})
        print(f"{len(done)} of {len(rows)}", flush=True)
        time.sleep(max(0, PAUSE - (time.time() - start)))
    table = markdown({"online demo": {"rows": done}})
    (RESULTS / f"{folder}_online.md").write_text(table)
    (RESULTS / f"{folder}_online_failures.json").write_text(
        json.dumps(failures(done), indent=1, ensure_ascii=False))
    print(table)
