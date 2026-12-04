@echo off
rem PipPilot PHONE MODE (Windows): lets your phone open the dashboard over your home Wi-Fi.
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
if not exist strategy_book.json python research.py --tfs 1h 4h
if not exist state.json python tracker.py init
set /p PIPPILOT_PASSWORD=Choose a password for phone access:
if "%PIPPILOT_PASSWORD%"=="" (echo Password cannot be empty. & pause & exit /b 1)
set PIPPILOT_HOST=0.0.0.0
echo If Windows Firewall asks, click "Allow access" for Private networks.
python app.py
pause
