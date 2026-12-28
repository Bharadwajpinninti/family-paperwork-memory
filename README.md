# Family Paperwork Memory

A private file cabinet for household bills, receipts, warranties and insurance.
Upload a photo or PDF, and a local AI reads it. You check the details, and the app
remembers due dates and expiries. Everything runs on your own computer.

**On 50 unseen dummy papers, the app got 98% of the details right.** With a one-line prompt
the same AI got 68% and made up 100 values. The app made up 3.

[What it does](#what-it-does) · [Requirements](#requirements) · [Set up](#set-up-mac) ·
[Demo](#demo-3-minutes) · [Results](#results) · [How it works](#how-it-works) · [Online demo](#online-demo) · [Privacy](#privacy)

## What it does

- Reads the type, item, shop, amount, dates, warranty length and paid status from a photo or PDF
- Shows you everything to check and edit before saving, and asks for a missing date instead of guessing
- Warns about dates that can't be right
- Shows upcoming dues and expiries, and monthly spending
- Answers questions such as "Is my fridge under warranty?"
- Sends reminder emails (optional)

**Built with:** Python 3.12, Streamlit, FastAPI, SQLite, Pydantic, Tesseract OCR,
Ollama (qwen3:8b), scikit-learn and APScheduler.

## Requirements

| Needed | Why |
|---|---|
| A Mac with [Homebrew](https://brew.sh) | Built and tested only on a MacBook Pro (M5 Pro, 24 GB memory) |
| About 5 GB of free disk space, plus the Python packages | For the AI model |
| [uv](https://docs.astral.sh/uv/) | Installs Python 3.12 and the packages |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) | Reads the words in a photo |
| [Ollama](https://ollama.com) with `qwen3:8b` | Runs the AI on your computer |

No API key or paid account is needed.

## Set up (Mac)

1. Get the code: on GitHub press **Code → Download ZIP** and unzip it, or use `git clone`.
2. Open Terminal in the project folder and install everything:

   ```bash
   brew install uv tesseract ollama
   uv sync
   ```

3. Start Ollama and leave it running:

   ```bash
   ollama serve
   ```

4. In a second Terminal tab, download the AI model:

   ```bash
   ollama pull qwen3:8b
   ```

After that it works without internet, except for email reminders.

## Start

Double-click `start.command` in Finder, or run `./start.command`. Your browser opens
http://127.0.0.1:8501. Press Ctrl + C in the Terminal window to stop.

## Demo (3 minutes)

Use the files in `sample_papers/`. To renew their dates: `uv run python -m eval.make_samples`

1. **Add a paper → `1_fridge_warranty.jpg`.** The expiry date isn't on the card. Python
   calculates it and says so. Save.
2. **Add `2_electricity_bill.jpg`.** Save, then open **Home** to see the days left.
3. **Add `3_broadband_bill_no_due_date.jpg`.** The app asks for the missing date instead of
   guessing from "within 15 days".
4. **Add `5_water_bill_wrong_date.jpg`.** The app warns that it is due before the bill date.
5. **Ask:** "Is my fridge under warranty?", then "What bills do I need to pay?"
6. Show the [results table](#results) and explain one failure.

## Results

Measured once on 50 dummy papers that were not used to build the app. 35 of them use
page layouts the app had never seen.

| Version | Details correct | Values made up |
|---|---|---|
| 1. Fixed rules, plain OCR | 63% | 1 |
| 2. Fixed rules, better OCR | 65% | 0 |
| 3. AI (qwen3:8b), one-line prompt | 68% | 100 |
| 4. AI, clear rules for each field | 95% | 13 |
| 5. Version 4 + Python checks the answer | 98% | 3 |
| **6. Version 5 + our own classifier (the app)** | **98%** | **3** |

| Field | Rules (1) | The app (6) |
|---|---|---|
| Paper type | 68% | 94% |
| Item | 8% | 100% |
| Shop | 30% | 100% |
| Amount | 60% | 96% |
| Purchase date | 32% | 100% |
| Due date | 88% | 100% |
| Expiry date | 92% | 96% |
| Warranty length | 92% | 98% |
| Paid or not | 88% | 98% |

Leaving a field empty counts as correct when the paper doesn't mention it. That is why
rules score well on fields that are often absent. Full tables, including blurry photos and
unseen layouts: [eval/results/test.md](eval/results/test.md).

**Paper-type classifier** (TF-IDF + logistic regression, 200 training papers): 92% on the
50 test papers. It got 15 of 15 right on known layouts and 31 of 35 on new ones. Its
mistakes were receipts called bills (3) and a bill called a receipt (1).

### Failures

All 9 mistakes out of 440 checked details:

| Papers | What went wrong | Cause |
|---|---|---|
| 009, 021, 022 | Library card called a warranty | "Card" and "keep" also appear on warranty cards |
| 013, 019 | Start date copied into the expiry date | The Python check only asks "is this date on the page?" |
| 023 | "12 months" given but not written | The AI worked it out from the start and end dates |
| 038 | Unpaid status missed | OCR lost the line in a blurry photo |
| 042, 046 | Amount left empty | OCR damaged the number, for example ₹ became % |

In 042 and 046 the AI did give an amount, and it was wrong. The Python check removed it, so
the user is left with an empty box instead of a wrong number.

### Limits of these numbers

- The papers are generated, with blur, tilt, shadow and noise added. Real papers will be
  harder: folds, handwriting, stamps and tables. Expect lower scores.
- One person wrote both the layouts and the app, and 50 papers is a small test.
- English only. The question-answering part was tried by hand, not measured.
- Not done yet: the comparison with a local vision model.
- The online demo uses a different AI. These numbers are not its score.

## How it works

```
photo or PDF -> OCR (Tesseract) -> AI (qwen3:8b) -> Python check -> you confirm -> SQLite
```

- **The AI only reads.** Python removes any date or amount that isn't in the text.
- **Python does the dates.** Each date is marked written, calculated or user.
- **Nothing is saved until you press Save.** The database only accepts a `ConfirmedPaper`.
- **Questions:** the AI finds which paper you mean. Python writes the answer from saved data.

| File | Job |
|---|---|
| `ui.py` | The screens (Streamlit) |
| `app/api.py` | The back end (FastAPI) |
| `app/ocr.py` | Cleans a photo and reads its words |
| `app/extract_llm.py` | Asks the AI for the details and checks them |
| `app/extract_rules.py` | The simple baseline without AI |
| `app/classifier.py` | Our trained paper-type model |
| `app/reader.py` | Joins the steps above |
| `app/dates.py`, `app/review.py` | Date maths, warnings and missing dates |
| `app/models.py`, `app/db.py` | The shape of a paper, and storage |
| `app/overview.py` | Coming up, and monthly spending |
| `app/questions.py` | Answers questions |
| `app/reminders.py` | Reminder emails |
| `online/demo.py`, `app/cloud_ai.py` | The public demo and its cloud AI |
| `eval/` | Dummy papers, training and scoring |

## Email reminders (optional)

Copy `.env.example` to `.env`, fill it in and restart. You get one email a week before and
one a day before each date. The app must be running. The email contains the item, shop,
amount and date, so those details leave your computer through your mail provider.

## Tests and measurements

```bash
uv run pytest                             # 78 tests
uv run python -m eval.make_papers         # make the dummy papers
uv run python -m eval.train_classifier    # train the classifier
uv run python -m eval.run_eval dev        # practice papers
uv run python -m eval.run_eval test       # final score, about 5 minutes
```

Improve the app using `dev` only. Tuning on `test` would make its score meaningless.

## Online demo

`online/demo.py` is a public version of the same app for trying it with dummy papers.

| | On your Mac | Online demo |
|---|---|---|
| AI | qwen3:8b, on your computer | Qwen 3.8 27B, on Groq's servers |
| Papers | Kept in `private_data/` | Temporary, separate for each visitor |
| Reminder emails | Optional | Off |
| Limit | None | 90 AI requests a day |

**To deploy it for free:**

1. Create an API key at [console.groq.com](https://console.groq.com).
2. At [share.streamlit.io](https://share.streamlit.io), create an app from this repository with
   the main file `online/demo.py` and Python 3.12.
3. In **Advanced settings → Secrets**, add `GROQ_API_KEY = "your key"`. Never put it in Git.

`packages.txt` tells Streamlit to install Tesseract. To measure the demo's AI on the test
papers, put the key in `.env` and run `uv run python -m eval.run_online test`.

## Privacy

This is about the Mac version. The online demo sends the words on a paper to Groq.


Papers and the database stay in `private_data/`, which Git ignores along with `.env`. The
app accepts connections from this computer only.
