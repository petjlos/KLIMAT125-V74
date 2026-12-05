@echo off
setlocal
cd /d "%~dp0"
echo Chon ZIP KLIMAT125_V69_PC_READY moi hoac WINDOWS_BLE cu.
echo Chi cai bo BLE, giu nguyen ma nguon PC va khoa QR.
powershell -NoProfile -STA -Command "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Windows.Forms; $d=New-Object Windows.Forms.OpenFileDialog; $d.Filter='ZIP files (*.zip)|*.zip'; if($d.ShowDialog() -ne 'OK'){exit 2}; $dest=Join-Path (Get-Location) 'PC\ble\bin'; $tmp=Join-Path $env:TEMP ('KLIMAT-BLE-'+[guid]::NewGuid()); try { Expand-Archive -LiteralPath $d.FileName -DestinationPath $tmp -Force; $src=$tmp; if(Test-Path (Join-Path $tmp 'ble\bin\KlimatBle.exe')){$src=Join-Path $tmp 'ble\bin'}; if(!(Test-Path (Join-Path $src 'KlimatBle.exe'))){throw 'ZIP khong dung cau truc BLE hoac PC_READY'}; New-Item -ItemType Directory -Path $dest -Force | Out-Null; Copy-Item (Join-Path $src '*') $dest -Recurse -Force; Write-Host 'Da cai bo BLE. Hay chay START_PC.bat.' } finally { if(Test-Path $tmp){Remove-Item -LiteralPath $tmp -Recurse -Force} }"
if errorlevel 1 echo Khong cai duoc BLE hoac da huy. Kiem tra file ZIP.
pause
