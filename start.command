#!/bin/zsh
# Double-click this file in Finder to start the app. Press Ctrl + C to stop it.
cd "${0:A:h}" || exit 1
export PATH="/opt/homebrew/bin:$PATH"

# Start the AI only if it isn't running already.
if ! curl -sf http://127.0.0.1:11434/api/version >/dev/null; then
  ollama serve >/dev/null 2>&1 &
fi

uv run uvicorn app.api:app --host 127.0.0.1 --port 8000 --log-level warning &

trap 'kill $(jobs -p) 2>/dev/null' EXIT
uv run streamlit run ui.py
