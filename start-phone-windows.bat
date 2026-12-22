@echo off
rem Runs FitMatcher so a phone on the same Wi-Fi can open it.
cd /d "%~dp0backend"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist .venv %PY% -m venv .venv || goto :error
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt || goto :error
set HOST=0.0.0.0
echo.
echo ============================================================
echo  Your computer's Wi-Fi address (use the one that looks like 192.168.x.x):
ipconfig | findstr /i "IPv4"
echo.
echo  On the phone, open Chrome and type:  http://THAT-ADDRESS:5000
echo  Phone and computer must be on the same Wi-Fi. Press Ctrl+C to stop.
echo ============================================================
echo.
python app.py
goto :eof
:error
echo Setup failed. See docs\installation-guide.md
pause