#!/usr/bin/env bash
# SolarShield AI - one-command launcher for macOS / Linux
set -e
cd "$(dirname "$0")"
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

if command -v python3 >/dev/null 2>&1; then PY=python3
elif command -v python >/dev/null 2>&1; then PY=python
else
  echo "Python was not found. Install Python 3.10 or newer from https://www.python.org/downloads/"
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "Creating a private Python environment in .venv ..."
  "$PY" -m venv .venv
fi
source .venv/bin/activate

echo "Installing required packages (first run can take a few minutes) ..."
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo "Starting the dashboard. A browser tab will open. Press Ctrl+C to stop it."
python -m streamlit run dashboard/app.py
