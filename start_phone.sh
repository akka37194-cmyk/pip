#!/usr/bin/env bash
# PipPilot PHONE MODE (Mac/Linux): lets your phone open the dashboard over your home Wi-Fi.
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt || { echo "pip install failed"; exit 1; }
[ -f strategy_book.json ] || python3 research.py --tfs 1h 4h
[ -f state.json ] || python3 tracker.py init
read -r -s -p "Choose a password for phone access: " PIPPILOT_PASSWORD; echo
[ -z "$PIPPILOT_PASSWORD" ] && { echo "Password cannot be empty."; exit 1; }
export PIPPILOT_PASSWORD PIPPILOT_HOST=0.0.0.0
python3 app.py
