@echo off
cd /d %~dp0

rem Evita que un clic dentro de la consola la congele (modo Seleccionar).
reg add "HKCU\Console" /v QuickEdit /t REG_DWORD /d 0 /f >nul 2>&1

if not exist .venv\Scripts\python.exe (
  echo Preparando entorno por primera vez...
  python -m venv .venv
  .venv\Scripts\python.exe -m pip install -q -r requirements.txt
)

rem Cierra una instancia anterior para arrancar siempre limpio.
powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort 8502 -State Listen -ErrorAction SilentlyContinue; if ($c) { Stop-Process -Id $c.OwningProcess -Force }" >nul 2>&1

rem Una sola ventana: el servidor corre aqu? y Python abre el navegador al estar listo.
.venv\Scripts\python.exe -m app 8502
