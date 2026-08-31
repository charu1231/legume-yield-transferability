#!/usr/bin/env bash
# Start the Plant Breeding Simulator (live web app) on http://0.0.0.0:5000
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
exec .venv/bin/python app.py