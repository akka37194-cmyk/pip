@echo off
rem PipPilot launcher (Windows). Double-click start.bat
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
if not exist strategy_book.json (
  echo First run: building the strategy book from real data - a minute or two...
  python research.py --tfs 1h 4h
)
if not exist state.json python tracker.py init
python app.py
pause
