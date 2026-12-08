#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 (3.10 - 3.12) is required. Install it from https://www.python.org/"
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "[1/3] Creating virtual environment (.venv)..."
  python3 -m venv .venv
fi

if ! .venv/bin/python -c "import streamlit" >/dev/null 2>&1; then
  echo "[2/3] Installing dependencies from requirements.txt..."
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt
fi

if [ ! -f "data/netragraph.db" ]; then
  echo "[3/3] Generating synthetic dataset & SQLite DB..."
  .venv/bin/python data/generate_data.py
fi

echo "Launching NetraGraph on http://localhost:8501 ..."
exec .venv/bin/streamlit run app.py
