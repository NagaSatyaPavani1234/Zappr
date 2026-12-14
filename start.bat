@echo off
rem Double-click this file to start Zappr. Keep this window open while you use it.
title Zappr - KEEP THIS WINDOW OPEN
cd /d "%~dp0"

if not exist "backend\.venv\Scripts\python.exe" (
  echo First time setup: installing the Python packages. This takes a few minutes...
  python -m venv backend\.venv || goto failed
  backend\.venv\Scripts\python -m pip install -q -r backend\requirements.txt || goto failed
)
if not exist "frontend\node_modules" (
  echo First time setup: installing the website packages...
  call npm install --prefix frontend || goto failed
)

rem If Zappr is already open in another window, stop it, so this window always uses the newest settings.
powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue; foreach ($p in @($c.OwningProcess | Select-Object -Unique)) { $w = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $p); if ($w.CommandLine -like '*uvicorn app.main:app*') { Write-Host 'Zappr was already open in another window. Restarting it here. You can close the old window.'; Stop-Process -Id $p -Force; Start-Sleep 2 } else { Write-Host 'Another program is using port 8000. Close it first, or restart the computer.' } }"

backend\.venv\Scripts\python setup_env.py
echo Preparing the website...
call npm run build --prefix frontend --silent -- --logLevel error || goto failed

echo.
echo  Zappr is starting. Your browser will open http://localhost:8000
echo  To stop Zappr, close this window.
echo.
start "" /min cmd /c "timeout /t 6 /nobreak >nul & start http://localhost:8000"
cd backend
.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --log-level warning

:failed
echo.
echo Zappr stopped. If you see an error above, take a photo of it and share it.
pause
