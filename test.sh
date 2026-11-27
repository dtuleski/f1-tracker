#!/usr/bin/env bash
# Runs every test (example-based and property-based).
# Property-based tests use the Hypothesis "ci" profile: fixed seed, failures print
# the shrunk example and a @reproduce_failure line to replay it.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Creating virtual environment in .venv ..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if [ ! -f .venv/.dev-installed ] || [ requirements-dev.txt -nt .venv/.dev-installed ] || [ requirements.txt -nt .venv/.dev-installed ]; then
  python -m pip install --quiet --upgrade pip
  python -m pip install --quiet -r requirements-dev.txt
  touch .venv/.dev-installed
fi

HYPOTHESIS_PROFILE="${HYPOTHESIS_PROFILE:-ci}" python -m pytest "$@"
