"""The screens. Start the whole app with start.command (see README)."""

import json
import os
import time
from datetime import date
from pathlib import Path
from uuid import uuid4

import httpx
import pandas as pd
import pypdfium2 as pdfium
import streamlit as st

from app.cloud_ai import online
from app.dates import calculate_expiry, find_date_warnings
from app.models import DateSource, PaperType
from app.ocr import page_scale
from app.review import QUESTIONS, missing_dates, source_of

API = os.getenv("PAPERWORK_API", "http://127.0.0.1:8000")
SAMPLES = Path(__file__).parent / "sample_papers"
TYPES = [t.value for t in PaperType]
PAID = {"Not known": None, "Paid": True, "Not paid": False}
DATE_FIELDS = ("purchase_date", "due_date", "expiry_date")
OLDEST, NEWEST = date(1980, 1, 1), date(2100, 12, 31)


# ---------- small helpers ----------

@st.cache_resource(show_spinner="Starting…")
def wait_for_back_end() -> None:
    """The screens can open a few seconds before the back end is ready."""
    for attempt in range(30):
        try:
            httpx.get(API + "/status", timeout=5)
            return
        except httpx.TransportError:
            if attempt == 29:
                raise
            time.sleep(1)


def call(method: str, path: str, **options):
    """Send a request to the back end. On a problem, show it and return None."""
    try:
        wait_for_back_end()
        headers = {}
        if online():  # keeps each demo visitor's papers apart
            headers["X-Visitor"] = st.session_state.setdefault("visitor", uuid4().hex)
        response = httpx.request(method, API + path, timeout=240, headers=headers, **options)
    except httpx.HTTPError:
        st.error("The back end isn't answering. " + (
            "Please refresh the page." if online() else "Close the app and open start.command again."))
        return None
    if response.is_error:
        try:
            detail = response.json().get("detail")
        except ValueError:
            detail = None
        st.error(detail if isinstance(detail, str) else "Something went wrong. Please try again.")
        return None
    return response


def to_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def show_date(value: str | None) -> str:
    return f"{date.fromisoformat(value):%d %b %Y}" if value else "Not known"


def money(value) -> str:
    return "Not known" if value is None else f"₹{float(value):,.2f}"


def title(paper: dict) -> str:
    name = " · ".join(part for part in (paper["item"], paper["shop"]) if part)
    return name or f"{paper['paper_type'].title()} #{paper['id']}"


def show_file(content: bytes, is_pdf: bool) -> None:
    if not is_pdf:
        st.image(content, width="stretch")
        return
    with pdfium.PdfDocument(content) as pdf:
        for i in range(min(len(pdf), 5)):
            page = pdf[i]
            st.image(page.render(scale=page_scale(page, 2)).to_pil(), width="stretch")


def flash(message: str) -> None:
    """Show a message after the page reloads."""
    st.session_state["flash"] = message


# ---------- the check-and-edit form ----------

def paper_form(start: dict, key: str, button: str) -> dict | None:
    """Show editable details. Returns them only when the user presses the button."""
    left, right = st.columns(2)
    kind = left.selectbox("Type", TYPES, index=TYPES.index(start.get("paper_type") or "other"),
                          format_func=str.title, key=f"{key}_type")
    paid_now = next(label for label, value in PAID.items() if value is start.get("is_paid"))
    paid = right.selectbox("Paid?", list(PAID), index=list(PAID).index(paid_now), key=f"{key}_paid")
    item = left.text_input("Item or service", start.get("item") or "", key=f"{key}_item")
    shop = right.text_input("Shop or company", start.get("shop") or "", key=f"{key}_shop")
    amount_now = start.get("amount")
    amount = left.number_input("Amount (₹)", min_value=0.0, step=1.0, format="%.2f", key=f"{key}_amount",
                               value=None if amount_now is None else float(amount_now))
    months = right.number_input("Warranty (months)", min_value=1, step=1,
                                value=start.get("warranty_months"), key=f"{key}_months")

    earlier = {name: to_date(start.get(name)) for name in DATE_FIELDS}
    earlier_source = {name: start.get(f"{name}_source") for name in DATE_FIELDS}
    if earlier_source["expiry_date"] == DateSource.CALCULATED:
        # Leave the box empty so it is worked out again if other details change.
        earlier["expiry_date"] = None

    labels = {"purchase_date": "Bill or purchase date", "due_date": "Due date",
              "expiry_date": "Expiry date"}
    values = {}
    first, second = st.columns(2)
    for column, name in zip((first, second, first), DATE_FIELDS):
        values[name] = column.date_input(labels[name], value=earlier[name], format="DD/MM/YYYY",
                                         min_value=OLDEST, max_value=NEWEST, key=f"{key}_{name}")
        if values[name] and values[name] == earlier[name] and earlier_source[name]:
            column.caption(f"Source: {earlier_source[name]}")

    sources = {name: source_of(values[name], earlier[name], earlier_source[name])
               for name in DATE_FIELDS}
    if values["expiry_date"] is None:
        worked_out = calculate_expiry(values["purchase_date"], months)
        if worked_out:
            values["expiry_date"], sources["expiry_date"] = worked_out, DateSource.CALCULATED
            st.info(f"Expiry **{worked_out:%d %b %Y}** was **calculated** from the purchase date "
                    f"and {months} months. To use another date, enter it above.")

    for warning in find_date_warnings(*values.values(), today=date.today()):
        st.warning(f"{warning}. Please check it.")

    waiting = []
    for name in missing_dates(PaperType(kind), values):
        st.markdown(f"**{QUESTIONS[name]}** I couldn't find it. Enter it above, or skip it.")
        skipped = st.checkbox("Skip this date", key=f"{key}_skip_{name}")
        if not skipped:
            waiting.append(name)

    if not st.button(button, type="primary", disabled=bool(waiting), key=f"{key}_save"):
        return None
    return {
        "paper_type": kind,
        "item": item.strip() or None,
        "shop": shop.strip() or None,
        "amount": None if amount is None else f"{amount:.2f}",
        "warranty_months": months,
        "is_paid": PAID[paid],
        **{name: value.isoformat() if value else None for name, value in values.items()},
        **{f"{name}_source": source for name, source in sources.items()},
    }


# ---------- pages ----------

def home_page() -> None:
    st.title("Coming up")
    days = st.segmented_control("Show the next", [7, 30, 90, 365], default=30,
                                format_func=lambda n: f"{n} days") or 30
    response = call("GET", "/upcoming", params={"days": days})
    if response is None:
        return
    events = response.json()
    if not events:
        st.success("Nothing is due or expiring in this period.")
        if online():
            st.caption("New here? Open **Add a paper** and try a sample.")
    for event in events:
        left = event["days_left"]
        with st.container(border=True):
            info, when = st.columns([3, 1])
            info.markdown(f"**{event['title']}**")
            verb = "Pay by" if event["kind"] == "due" else "Expires on"
            extra = f" · {money(event['amount'])}" if event["amount"] is not None else ""
            info.caption(f"{verb} {show_date(event['event_date'])} ({event['source']}){extra}")
            if left < 0:
                when.error(f"{-left} days late")
            elif left <= 7:
                when.warning("Today" if left == 0 else f"{left} days left")
            else:
                when.info(f"{left} days left")
            if event["kind"] == "due" and when.button("Mark paid", key=f"home_paid_{event['paper_id']}"):
                if call("PATCH", f"/papers/{event['paper_id']}/paid", json={"is_paid": True}):
                    st.rerun()


def add_page() -> None:
    st.title("Add a paper")
    # A new number gives an empty upload box after each save.
    turn = st.session_state.setdefault("add_turn", 0)
    upload = st.file_uploader("Choose a photo or PDF", type=["jpg", "jpeg", "png", "pdf"],
                              key=f"upload_{turn}")
    sample = None
    if online() and upload is None:
        sample = st.selectbox("Or try a sample paper", sorted(SAMPLES.iterdir()), index=None,
                              format_func=lambda path: path.stem[2:].replace("_", " ").capitalize(),
                              placeholder="Choose a sample", key=f"sample_{turn}")
    if upload is None and sample is None:
        where = "" if online() else "The file is read on this computer. "
        st.caption(where + "Nothing is saved until you press Save.")
        return

    if upload is not None:
        name, content, file_id = upload.name, upload.getvalue(), upload.file_id
    else:
        name, content, file_id = sample.name, sample.read_bytes(), f"{turn}_{sample.stem}"
    if st.session_state.get("read_id") != file_id:
        with st.spinner("Reading your paper…"):
            response = call("POST", "/read", files={"file": (name, content)})
        if response is None:
            return
        st.session_state["read_id"], st.session_state["reading"] = file_id, response.json()
    reading = st.session_state["reading"]

    picture, form = st.columns([1, 2], gap="medium")
    with picture:
        show_file(content, name.lower().endswith(".pdf"))
        with st.expander("Words found in the file"):
            st.text(reading["text"] or "None")
    with form:
        st.subheader("Check the details")
        if reading["problem"]:
            st.warning(reading["problem"])
        start = dict(reading["details"])
        for field in DATE_FIELDS:
            start[f"{field}_source"] = "written" if start[field] else None
        confirmed = paper_form(start, f"add_{file_id}", "Save")
        if confirmed and call("POST", "/papers", data={"paper": json.dumps(confirmed)},
                              files={"file": (name, content)}):
            st.session_state["add_turn"] += 1
            flash("Saved.")
            st.rerun()


def paper_card(paper: dict) -> None:
    pid = paper["id"]
    with st.expander(f"{title(paper)} — {paper['paper_type']}"):
        if st.session_state.get("editing") == pid:
            changed = paper_form(paper, f"edit_{pid}", "Save changes")
            if st.button("Cancel", key=f"cancel_{pid}"):
                del st.session_state["editing"]
                st.rerun()
            if changed and call("PUT", f"/papers/{pid}", json=changed):
                del st.session_state["editing"]
                flash("Changes saved.")
                st.rerun()
            return

        one, two, three = st.columns(3)
        one.markdown(f"**Amount**  \n{money(paper['amount'])}")
        paid = {True: "Paid", False: "Not paid", None: "Not known"}[paper["is_paid"]]
        two.markdown(f"**Status**  \n{paid}")
        length = f"{paper['warranty_months']} months" if paper["warranty_months"] else "Not known"
        three.markdown(f"**Warranty**  \n{length}")
        for column, name, label in zip((one, two, three), DATE_FIELDS, ("Date", "Due", "Expiry")):
            source = f" ({paper[f'{name}_source']})" if paper[name] else ""
            column.markdown(f"**{label}**  \n{show_date(paper[name])}{source}")

        buttons = st.columns(4)
        if paper["is_paid"] is not True and buttons[0].button("Mark paid", key=f"paid_{pid}"):
            if call("PATCH", f"/papers/{pid}/paid", json={"is_paid": True}):
                st.rerun()
        if buttons[1].button("Edit", key=f"edit_button_{pid}"):
            st.session_state["editing"] = pid
            st.rerun()
        with buttons[2].popover("Delete"):
            st.write("Delete this paper and its file? This can't be undone.")
            if st.button("Yes, delete", key=f"delete_{pid}") and call("DELETE", f"/papers/{pid}"):
                flash("Deleted.")
                st.rerun()
        if paper["original_file"] and st.toggle("Show the original", key=f"show_{pid}"):
            if response := call("GET", f"/papers/{pid}/file"):
                show_file(response.content, paper["original_file"].endswith(".pdf"))


def papers_page() -> None:
    st.title("My papers")
    words, kind = st.columns([3, 1])
    search = words.text_input("Search by item or shop")
    chosen = kind.selectbox("Type", ["all", *TYPES], format_func=str.title)
    params = {"search": search} | ({} if chosen == "all" else {"paper_type": chosen})
    response = call("GET", "/papers", params=params)
    if response is None:
        return
    if not response.json():
        st.info("No papers found.")
    for paper in response.json():
        paper_card(paper)


def ask_page() -> None:
    st.title("Ask about your papers")
    with st.form("ask"):
        question = st.text_input("Your question", placeholder="Is my fridge under warranty?", max_chars=500)
        pressed = st.form_submit_button("Ask", type="primary")
    if not pressed or not question.strip():
        return
    with st.spinner("Looking through your papers…"):
        response = call("POST", "/ask", json={"question": question})
    if response is None:
        return
    result = response.json()
    st.markdown(result["answer"])
    if result["paper_ids"]:
        st.caption("Based on paper " + ", ".join(f"#{i}" for i in result["paper_ids"]))


def spending_page() -> None:
    st.title("Monthly spending")
    response = call("GET", "/spending")
    if response is None:
        return
    rows = response.json()
    if not rows:
        st.info("Save a paper with an amount and a date to see it here.")
        return
    frame = pd.DataFrame(rows)
    frame["total"] = frame["total"].astype(float)
    table = frame.pivot(index="month", columns="paper_type", values="total").fillna(0)
    table.columns = [name.title() for name in table.columns]
    st.bar_chart(table, y_label="Rupees", x_label="Month")
    table["Total"] = table.sum(axis=1)
    st.dataframe(table.style.format("₹{:,.2f}"))
    st.caption("By bill date, paid or not. Warranty cards are left out so a purchase isn't counted twice.")


st.set_page_config(page_title="Family Paperwork Memory", page_icon=":material/folder_open:", layout="wide")
page = st.navigation([
    st.Page(home_page, title="Home", icon=":material/home:", default=True),
    st.Page(add_page, title="Add a paper", icon=":material/add_a_photo:"),
    st.Page(papers_page, title="My papers", icon=":material/folder:"),
    st.Page(ask_page, title="Ask", icon=":material/chat:"),
    st.Page(spending_page, title="Spending", icon=":material/bar_chart:"),
])
if online():
    st.info("**Online demo: please use dummy papers only.** The words on a paper are sent to an AI "
            "service (Groq). Only you can see what you save. It is temporary, and refreshing the page "
            "starts again. The full version runs privately on your own computer.")
if message := st.session_state.pop("flash", None):
    st.toast(message)
page.run()
