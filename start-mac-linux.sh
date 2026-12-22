#!/usr/bin/env sh
set -e
cd "$(dirname "$0")/backend"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
echo "FitMatcher: open http://localhost:5000 in your browser. Press Ctrl+C to stop."
python app.py
