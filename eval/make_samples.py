"""Makes five dummy papers for trying out the app. Dates are set around today.

Run: uv run python -m eval.make_samples
"""

import random
from datetime import date, timedelta
from pathlib import Path

from app.dates import add_months
from eval.make_papers import draw, make_photo, make_text_pdf

FOLDER = Path("sample_papers")


def show(day: date) -> str:
    return day.strftime("%d/%m/%Y")


def main() -> None:
    today = date.today()
    FOLDER.mkdir(exist_ok=True)
    papers = {
        # A warranty with no end date, so Python has to calculate it.
        "1_fridge_warranty.jpg": f"""#WARRANTY CARD
Dummy Appliances Ltd
Product: Refrigerator 253L
Serial No: K810681
Purchase date: {show(add_months(today, -7))}
Warranty period: 1 year
Keep this card safe.""",
        "2_electricity_bill.jpg": f"""#Dummy State Power Board
Electricity BILL
Consumer No: A204518|Bill Date: {show(today - timedelta(days=9))}
Name: A. Sample
Energy charges|Rs. 1,850.00
Tax|Rs. 333.00
Total Amount Payable|Rs. 2,183.00
Due Date|{show(today + timedelta(days=5))}
Status: UNPAID""",
        # The due date is not written, so the app should ask for it.
        "3_broadband_bill_no_due_date.jpg": f"""#Example Fibre Net
Monthly statement for your Broadband service
Account number|B771203
Statement date|{show(today - timedelta(days=3))}
Plan rental|Rs. 799.00
GST 18%|Rs. 143.82
AMOUNT DUE|Rs. 942.82
Kindly settle within 15 days""",
        "4_car_insurance.pdf": f"""#Dummy General Insurance
Car Insurance Policy Schedule
Policy No: M553120
Insured: C. Dummy
Policy start date|{show(add_months(today, -11))}
Policy end date|{show(add_months(today, 1))}
Sum insured|Rs. 6,00,000.00
Total premium|Rs. 11,328.00
Paid by UPI""",
        # Wrong on purpose: it is due before the bill date.
        "5_water_bill_wrong_date.jpg": f"""#Sample City Water Works
Water Bill cum Notice
Bill No. X330914   Dated {show(today - timedelta(days=4))}
Net payable|Rs. 640.00
Last date for payment: {show(today - timedelta(days=40))}
Payment pending""",
    }
    for name, text in papers.items():
        lines, rng = text.splitlines(), random.Random(name)
        if name.endswith(".pdf"):
            make_text_pdf(lines, FOLDER / name)
        else:
            make_photo(draw(lines, rng), "photo", rng).save(FOLDER / name, quality=90)
    print(f"Made {len(papers)} papers in {FOLDER}/")


if __name__ == "__main__":
    main()
