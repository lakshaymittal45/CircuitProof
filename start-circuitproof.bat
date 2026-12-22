@echo off
setlocal

cd /d "%~dp0"

set "BACKEND_READY=0"
set "FRONTEND_READY=0"
set "START_ERROR=0"

curl.exe --silent --fail http://127.0.0.1:8000/health | findstr /c:"circuitproof-backend" >nul
if not errorlevel 1 (
    echo CircuitProof backend is already running.
    set "BACKEND_READY=1"
) else (
    powershell.exe -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
    if errorlevel 1 (
        echo Starting CircuitProof backend...
        start "CircuitProof Backend" cmd.exe /k "cd /d ""%~dp0backend"" && .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    ) else (
        echo ERROR: Port 8000 is occupied by a service other than CircuitProof.
        set "START_ERROR=1"
    )
)

curl.exe --silent --fail http://127.0.0.1:5173/ | findstr /c:"CircuitProof" >nul
if not errorlevel 1 (
    echo CircuitProof frontend is already running.
    set "FRONTEND_READY=1"
) else (
    powershell.exe -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
    if errorlevel 1 (
        echo Starting CircuitProof frontend...
        start "CircuitProof Frontend" cmd.exe /k "cd /d ""%~dp0frontend"" && npm run dev -- --host 127.0.0.1"
    ) else (
        echo ERROR: Port 5173 is occupied by a service other than CircuitProof.
        set "START_ERROR=1"
    )
)

if "%BACKEND_READY%"=="0" goto wait_backend
goto check_frontend

:wait_backend
set /a BACKEND_WAIT=0
:wait_backend_loop
curl.exe --silent --fail http://127.0.0.1:8000/health | findstr /c:"circuitproof-backend" >nul
if not errorlevel 1 (
    set "BACKEND_READY=1"
    goto check_frontend
)
set /a BACKEND_WAIT+=1
if %BACKEND_WAIT% GEQ 30 goto check_frontend
timeout /t 1 /nobreak >nul
goto wait_backend_loop

:check_frontend
if "%FRONTEND_READY%"=="1" goto report_status
if "%START_ERROR%"=="1" goto report_status
set /a FRONTEND_WAIT=0
:wait_frontend_loop
curl.exe --silent --fail http://127.0.0.1:5173/ | findstr /c:"CircuitProof" >nul
if not errorlevel 1 (
    set "FRONTEND_READY=1"
    goto report_status
)
set /a FRONTEND_WAIT+=1
if %FRONTEND_WAIT% GEQ 30 goto report_status
timeout /t 1 /nobreak >nul
goto wait_frontend_loop

:report_status
echo.
if "%BACKEND_READY%"=="1" echo Backend:  http://127.0.0.1:8000 - ready
if not "%BACKEND_READY%"=="1" echo Backend:  not ready; check the backend terminal.
if "%FRONTEND_READY%"=="1" (
    echo Frontend: http://127.0.0.1:5173 - ready
    start "" "http://127.0.0.1:5173"
) else (
    echo Frontend: not ready; check the frontend terminal.
)
echo.

if "%START_ERROR%"=="1" exit /b 1
