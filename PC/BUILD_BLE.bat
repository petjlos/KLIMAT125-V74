@echo off
setlocal
cd /d "%~dp0"
where dotnet >nul 2>&1
if errorlevel 1 (
 echo Can .NET 8 SDK de build BLE mot lan. Hoac tai artifact Windows BLE tu GitHub Actions.
 echo https://dotnet.microsoft.com/download/dotnet/8.0
 pause
 exit /b 1
)
dotnet publish "ble\KlimatBle.csproj" -c Release -r win-x64 --self-contained true -o "%CD%\ble\bin"
if errorlevel 1 (echo BUILD BLE LOI. Gui log de kiem tra.) else (echo BUILD BLE OK. Chay START.bat.)
pause
