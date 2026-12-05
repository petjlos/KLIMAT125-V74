@echo off
setlocal
cd /d "%~dp0"
title KLIMAT 125 - QR Sync V6.9
if not exist "server.py" goto missing
if not exist "model.py" goto missing
if not exist "web\index.html" goto missing
if not exist "web\app.js" goto missing
if not exist "web\admin.html" goto missing
if not exist "qrcode\__init__.py" goto missing
if not exist "web\model.js" goto missing
where py >nul 2>&1
if errorlevel 1 goto try_python
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)" >nul 2>&1
if errorlevel 1 goto try_python
set "PY=py -3"
goto run
:try_python
where python >nul 2>&1
if errorlevel 1 goto no_python
python -c "import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)" >nul 2>&1
if errorlevel 1 goto no_python
set "PY=python"
:run
echo ============================================
echo KLIMAT 125 - QR SYNC V6.9
echo PC: http://127.0.0.1:8765/admin-v69
echo PANEL V6.9: http://127.0.0.1:8765/pc-v69?remote=1
echo Thu muc: %CD%
echo Quet mot QR LAN + Bluetooth tren trang quan ly. Ket noi truc tiep, khong can duyet.
echo Giu cua so nay mo. Ctrl+C de dung.
echo ============================================
%PY% -u server.py
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Loi khoi dong. Kiem tra Python, tep chuong trinh va cong 8765.
pause
exit /b %RESULT%
:missing
echo Thieu server.py, model.py hoac thu muc web.
echo Giai nen day du thu muc PC tu goi KLIMAT125_PC_READY va chay START.bat.
pause
exit /b 1
:no_python
echo Khong tim thay Python 3.9 tro len. Cai Python 3 va them vao PATH.
echo https://www.python.org/downloads/windows/
pause
exit /b 1
