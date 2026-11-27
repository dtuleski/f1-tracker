#!/usr/bin/env bash
# Starts F1 Tracker: creates the virtual environment on first run, installs
# what's needed, starts the app on this MacBook only and opens the browser.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "First run: creating virtual environment in .venv ..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if [ ! -f .venv/.runtime-installed ] || [ requirements.txt -nt .venv/.runtime-installed ]; then
  echo "Installing app requirements ..."
  python -m pip install --quiet --upgrade pip
  python -m pip install --quiet -r requirements.txt
  touch .venv/.runtime-installed
fi

PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}" exec python -m app "$@"
