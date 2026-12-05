@echo off
setlocal
cd /d "%~dp0"
set "REPO=https://github.com/petjlos/KLIMAT125-V74.git"
if not exist ".github\workflows\build.yml" goto fail
if not exist "PC\server.py" goto fail
if not exist "Mobile\ios\build_ipa.sh" goto fail
where git >nul 2>&1 || goto fail
if not exist ".git" (
  git init -b main || goto fail
  git remote add origin %REPO% || goto fail
)
set "ORIGIN="
for /f "delims=" %%i in ('git remote get-url origin 2^>nul') do set "ORIGIN=%%i"
if not "%ORIGIN%"=="%REPO%" (
  echo Sai dia chi origin. Kiem tra git remote -v. Khong thay doi repo.
  goto fail
)
git fetch origin main || goto fail
git rev-parse --verify HEAD >nul 2>&1
if errorlevel 1 (
  git reset --mixed origin/main || goto fail
)
for /f "delims=" %%i in ('git branch --show-current') do set "BRANCH=%%i"
if not "%BRANCH%"=="main" goto fail
git merge-base --is-ancestor origin/main HEAD || goto fail
git status --short
echo.
echo Thu muc nay se thay the ma nguon V7.8 cu tren main bang PC va Mobile V7.9.
echo Khoa QR, file build va file IPA/APK khong duoc dua len GitHub.
choice /c YN /m "Dong y cap nhat repository"
if errorlevel 2 goto end
git add -A || goto fail
git diff --cached --quiet
if errorlevel 1 (
  git commit -m "KLIMAT V7.9 unified PC Mobile" || goto fail
)
git push -u origin main || goto fail
echo CAP NHAT THANH CONG. Mo GitHub Actions de xem build.
start "" "https://github.com/petjlos/KLIMAT125-V74/actions"
goto end
:fail
echo CAP NHAT CHUA THANH CONG. Xem loi phia tren; khong force push.
:end
pause
