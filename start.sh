#!/usr/bin/env bash
# PipPilot launcher (macOS / Linux). Double-click or run: ./start.sh
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt || { echo "pip install failed"; exit 1; }
[ -f strategy_book.json ] || { echo "First run: building the strategy book from real data (a minute or two)..."; python3 research.py --tfs 1h 4h; }
[ -f state.json ] || python3 tracker.py init
python3 app.py
