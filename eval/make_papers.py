"""Makes dummy papers as pictures and PDFs, with the correct answers.

Run: uv run python -m eval.make_papers
"""

import json
import random
import re
import shutil
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.dates import add_months
from app.extract_llm import FIELDS
from eval.layouts import LAYOUTS

DATA = Path("eval/data")
FONT_DIR = Path("/System/Library/Fonts/Supplemental")
FONTS = ["Arial", "Courier New", "Times New Roman", "Verdana", "Georgia"]
RUPEE_FONT = "Georgia"  # the only one of these with a rupee sign
PRACTICE_LAYOUTS, UNSEEN_LAYOUTS = [0, 1, 2], [3, 4]

# Practice and test papers never share a shop or an item.
WORDS = {
    "practice": {
        "bill": (["Dummy State Power Board", "Sample City Water Works", "Example Fibre Net"],
                 ["Electricity", "Water", "Broadband"]),
        "receipt": (["Dummy Electronics", "Sample Home Store", "Example Fashions"],
                    ["LED Television 43 inch", "Mixer Grinder", "Cotton Kurta", "Office Chair"]),
        "warranty": (["Dummy Appliances Ltd", "Sample Kitchen Co"],
                     ["Refrigerator 253L", "Gas Stove 3 Burner", "Water Purifier"]),
        "insurance": (["Dummy General Insurance", "Sample Life Assurance"],
                      ["Health Insurance", "Car Insurance"]),
        "other": (["Dummy Public School", "Sample Housing Society", "Example Clinic"], [""]),
    },
    "test": {
        "bill": (["Northwind Energy Supply", "Bluebrook Gas Services", "Tallpine Mobile",
                  "Riverbend Water Dept"],
                 ["Electricity", "Piped Gas", "Mobile Postpaid", "Water"]),
        "receipt": (["Maple Lane Traders", "Copperfield Digital", "Orchid Furnishings"],
                    ["Washing Machine 7kg", "Bluetooth Speaker", "Wooden Bookshelf",
                     "Ceiling Fan", "Running Shoes"]),
        "warranty": (["Zephyr Cooling Systems", "Brightleaf Audio", "Ironwood Tools"],
                     ["Split Air Conditioner 1.5T", "Wireless Headphones", "Cordless Drill",
                      "Microwave Oven"]),
        "insurance": (["Harbourline Insurance", "Evergreen Assurance"],
                      ["Two Wheeler Insurance", "Family Health Cover", "Home Insurance"]),
        "other": (["Hilltop Primary School", "Lakeview Residents Group", "Greenfield Library"],
                  [""]),
    },
}
PEOPLE = ["A. Sample", "B. Example", "C. Dummy", "D. Placeholder"]
PAID = ["PAID BY UPI", "Payment received, thank you", "Status: PAID", "Paid in cash"]
UNPAID = ["Status: UNPAID", "Payment pending", "NOT PAID"]


def indian_commas(value: float) -> str:
    whole, paise = f"{value:.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    head = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head)
    return f"{head + ',' if head else ''}{tail}.{paise}"


def make_facts(kind: str, words: str, rng: random.Random) -> tuple[dict, dict]:
    """Return the correct answers and how each value is written on the paper."""
    shops, items = WORDS[words][kind]
    subtotal = rng.randint(200, 60000)
    tax = round(subtotal * 0.18, 2)
    bought = date(2024, 1, 1) + timedelta(days=rng.randint(0, 1050))
    months = rng.choice([6, 12, 18, 24, 36, 60])
    shop, item = rng.choice(shops), rng.choice(items)
    if kind == "bill":  # a water company must not send an electricity bill
        shop, item = rng.choice(list(zip(shops, items, strict=True)))
    truth = {
        "shop": shop,
        "item": item,
        "amount": f"{subtotal + tax + (10 if kind == 'receipt' else 0):.2f}",
        "purchase_date": bought.isoformat(),
        "due_date": (bought + timedelta(days=rng.randint(10, 25))).isoformat(),
        "expiry_date": add_months(bought, months if kind == "warranty" else 12).isoformat(),
        "warranty_months": months,
        "is_paid": rng.random() < 0.6,
    }
    money = rng.choice(["Rs. {}", "Rs {}", "INR {}", "₹{}", "₹ {}", "{}", "Rs. {}/-"])
    style = rng.choice(["%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d-%b-%Y", "%d %B %Y", "%d.%m.%Y",
                        "%d/%m/%y"])

    def cash(value: float) -> str:
        text = indian_commas(value)
        return money.format(text.removesuffix(".00") if money.endswith("/-") else text)

    years = months // 12
    length = f"{months} months"
    if months % 12 == 0 and rng.random() < 0.6:
        length = f"{years} year{'s' if years > 1 else ''}"
    shown = {
        "shop": truth["shop"], "item": truth["item"], "months": length,
        "amount": cash(float(truth["amount"])), "sub": cash(subtotal), "tax": cash(tax),
        "big": cash(rng.randint(2, 20) * 100000),
        "paid": rng.choice(PAID if truth["is_paid"] else UNPAID),
        "ref": f"{rng.choice('ABKMX')}{rng.randint(100000, 999999)}",
        "phone": f"1800-000-{rng.randint(1000, 9999)}",
        "units": str(rng.randint(4600, 4999)), "person": rng.choice(PEOPLE),
    }
    for name in ("purchase_date", "due_date", "expiry_date"):
        shown[name] = date.fromisoformat(truth[name]).strftime(style)
    return truth, shown


def write_lines(kind: str, layout: int, words: str, rng: random.Random):
    """Fill in a layout. An answer counts only if its value is on the paper."""
    truth, shown = make_facts(kind, words, rng)
    lines, used = [], set()
    for line in LAYOUTS[kind][layout].splitlines():
        if line.startswith("?"):
            if rng.random() < 0.35:
                continue
            line = line[1:]
        used |= set(re.findall(r"{(\w+)}", line))
        lines.append(line.format(**shown))
    used = {{"months": "warranty_months", "paid": "is_paid"}.get(name, name) for name in used}
    answers = {name: truth[name] if name in used else None for name in FIELDS if name != "paper_type"}
    return lines, {"paper_type": kind} | answers


def draw(lines: list[str], rng: random.Random) -> Image.Image:
    name = rng.choice(FONTS)
    bold = f"{name} Bold"
    if any("₹" in line for line in lines):
        name, bold = RUPEE_FONT, f"{RUPEE_FONT} Bold"
    size = rng.choice([24, 27, 30])
    fonts = {False: ImageFont.truetype(FONT_DIR / f"{name}.ttf", size),
             True: ImageFont.truetype(FONT_DIR / f"{bold}.ttf", int(size * 1.4))}
    width, margin, step = 1100, 70, int(size * 1.9)
    page = Image.new("RGB", (width, 2 * margin + step * (len(lines) + 1)), "white")
    pen = ImageDraw.Draw(page)
    y = margin
    for line in lines:
        font = fonts[line.startswith("#")]
        left, _, right = line.lstrip("#").partition("|")
        pen.text((margin, y), left, font=font, fill="#1a1a1a")
        if right:
            pen.text((width - margin - pen.textlength(right, font=font), y), right, font=font,
                     fill="#1a1a1a")
        y += step
    return page


def make_photo(page: Image.Image, level: str, rng: random.Random) -> Image.Image:
    """Make a clean page look like a phone photo: tilt, shadow, blur, low contrast."""
    if level == "clean":
        return page
    hard = level == "hard"
    tilt = rng.uniform(1.5, 3.5) if hard else rng.uniform(0, 1.2)
    photo = page.rotate(tilt * rng.choice([-1, 1]), expand=True, fillcolor="#b8b0a4",
                        resample=Image.Resampling.BICUBIC)
    shadow = Image.linear_gradient("L").rotate(rng.choice([0, 90, 180, 270])).resize(photo.size)
    dark = Image.new("RGB", photo.size, "#5a5348")
    strength = 0.6 if hard else 0.3
    photo = Image.composite(dark, photo, shadow.point(lambda v: int(v * strength)))
    if hard:
        small = (int(photo.width * 0.62), int(photo.height * 0.62))
        photo = photo.resize(small, Image.Resampling.BILINEAR)
    photo = photo.filter(ImageFilter.GaussianBlur(0.9 if hard else 0.6))
    noise = Image.effect_noise(photo.size, 40 if hard else 18).convert("RGB")
    return Image.blend(photo, noise, 0.12 if hard else 0.06)


def make_text_pdf(lines: list[str], path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("Paper", fname=FONT_DIR / f"{RUPEE_FONT}.ttf")
    for line in lines:
        pdf.set_font("Paper", size=17 if line.startswith("#") else 12)
        left, _, right = line.lstrip("#").partition("|")
        pdf.cell(130, 10, left)
        pdf.cell(0, 10, right, align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def make_one(job: tuple) -> dict:
    folder, number, kind, layout, words = job
    rng = random.Random(f"{folder}-{number}")
    lines, answers = write_lines(kind, layout, words, rng)
    look = ["clean", "photo", "photo", "hard", "pdf"][number % 5]
    if look == "pdf":
        path = DATA / folder / f"{number:03}.pdf"
        make_text_pdf(lines, path)
    else:
        path = DATA / folder / f"{number:03}.jpg"
        make_photo(draw(lines, rng), look, rng).save(path, quality=60 if look == "hard" else 88)
    return {"file": path.name, "look": look, "layout": f"{kind}-{layout}",
            "unseen_layout": layout in UNSEEN_LAYOUTS, "answers": answers}


def make_set(folder: str, count_per_type: int, layouts: list[int], words: str) -> None:
    shutil.rmtree(DATA / folder, ignore_errors=True)
    (DATA / folder).mkdir(parents=True)
    pairs = [(kind, layouts[i % len(layouts)]) for i in range(count_per_type) for kind in LAYOUTS]
    # Shuffled so that type, layout and photo quality do not line up.
    random.Random(folder).shuffle(pairs)
    jobs = [(folder, n, kind, layout, words) for n, (kind, layout) in enumerate(pairs)]
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(make_one, jobs))
    (DATA / folder / "answers.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    print(f"{folder}: {len(rows)} papers")


if __name__ == "__main__":
    make_set("dev", 4, PRACTICE_LAYOUTS, "practice")          # 20, to improve the app
    make_set("train", 40, PRACTICE_LAYOUTS, "practice")       # 200, to train the classifier
    make_set("test", 10, [0, 3, 1, 4, 3, 2, 4, 3, 4, 3], "test")  # 50, only for the final score
