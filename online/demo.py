"""Starts the public online demo. Your own Mac should use start.command instead.

One process runs both parts: the back end in a background thread, and the screens.
"""

import os
import runpy
import sys
import tempfile
import threading
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
PORT = 8100  # not 8000, so the demo can never reach the private version


@st.cache_resource(show_spinner="Starting…")
def start_back_end() -> None:
    """Runs once, however many people open the demo."""
    os.environ["TZ"] = "Asia/Kolkata"  # so "today" is right in India
    time.tzset()
    os.environ["PAPERWORK_ONLINE"] = "1"
    os.environ["PAPERWORK_API"] = f"http://127.0.0.1:{PORT}"
    # A new empty folder, never private_data.
    os.environ["PAPERWORK_DATA"] = tempfile.mkdtemp(prefix="paperwork-demo-")
    load_dotenv(ROOT / ".env")
    if not os.getenv("GROQ_API_KEY"):
        try:
            os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]
        except (KeyError, FileNotFoundError):
            pass  # the app still opens, and says that the key is missing

    import uvicorn
    from PIL import Image

    from app.api import app
    Image.MAX_IMAGE_PIXELS = 15_000_000  # Pillow refuses photos over twice this size
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()


if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
start_back_end()
runpy.run_path(str(ROOT / "ui.py"))
