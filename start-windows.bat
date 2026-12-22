@echo off
cd /d "%~dp0backend"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist .venv %PY% -m venv .venv || goto :error
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt || goto :error
echo.
echo FitMatcher: open http://localhost:5000 in your browser. Press Ctrl+C to stop.
python app.py
goto :eof
:error
echo Setup failed. See docs\installation-guide.md
pause
