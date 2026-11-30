@echo off
chcp 65001 >nul
cd /d %~dp0

if not exist .venv\Scripts\python.exe (
  echo Preparando entorno por primera vez...
  python -m venv .venv
)
.venv\Scripts\python.exe -m pip install -q -r requirements.txt

rem Cierra solo una instancia anterior de esta app, no cualquier proceso del puerto.
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter 'Name = ''python.exe''' | Where-Object { $_.CommandLine -like '*-m app*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1

rem El servidor corre aquí y Python abre el navegador al estar listo.
.venv\Scripts\python.exe -m app 8502
