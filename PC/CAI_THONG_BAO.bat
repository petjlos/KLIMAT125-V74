@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto fallback
py -3 notify.py
goto end
:fallback
python notify.py
:end
pause
