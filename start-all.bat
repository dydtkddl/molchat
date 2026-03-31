@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

:: ============================================================
:: MolChat v3 — Auto Start Script (Windows)
:: ============================================================

set "PROJECT_DIR=C:\Users\user\Desktop\molchat\molchat\v3"
set "LOG_DIR=%TEMP%\molchat-logs"

:: 로그 폴더 생성
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

echo ============================================
echo  MolChat v3 Starting...
echo  %date% %time%
echo ============================================

:: ── 1. Kill existing processes ──
echo [1/4] Cleaning up old processes...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8333 " ^| findstr "LISTENING"') do (
    echo   Killing PID %%a (port 8333)
    taskkill /PID %%a /F >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":3000 " ^| findstr "LISTENING"') do (
    echo   Killing PID %%a (port 3000)
    taskkill /PID %%a /F >nul 2>&1
)
timeout /t 2 /nobreak >nul

:: ── 2. Activate conda ──
echo [2/4] Activating conda environment...
call %USERPROFILE%\miniconda3\Scripts\activate.bat molchat
if errorlevel 1 (
    echo   [ERROR] conda activate failed
    echo   miniconda3 경로를 확인하세요
    pause
    exit /b 1
)

:: ── 3. Start Backend ──
echo [3/4] Starting backend (port 8333)...
cd /d "%PROJECT_DIR%\backend"
start /b "" cmd /c "uvicorn app.main:app --host 0.0.0.0 --port 8333 --workers 2 > "%LOG_DIR%\backend.log" 2>&1"
echo   Backend starting...

echo   Waiting for backend...
set "READY=0"
for /l %%i in (1,1,30) do (
    if !READY!==0 (
        curl -sf -m 5 http://localhost:8333/api/v1/health >nul 2>&1
        if !errorlevel!==0 (
            echo   [OK] Backend ready! (%%is^)
            set "READY=1"
        ) else (
            timeout /t 1 /nobreak >nul
        )
    )
)
if !READY!==0 (
    echo   [WARN] Backend not ready after 30s, continuing anyway...
)

:: ── 4. Start Frontend ──
echo [4/4] Starting frontend (port 3000)...
cd /d "%PROJECT_DIR%\frontend"

:: .env.local 생성
(
    echo NEXT_PUBLIC_API_URL=/molchat
    echo NEXT_PUBLIC_WS_URL=/molchat
    echo NEXT_PUBLIC_APP_NAME=MolChat
) > "%PROJECT_DIR%\frontend\.env.local"

echo   Building frontend...
call npm run build > "%LOG_DIR%\frontend-build.log" 2>&1
if errorlevel 1 (
    echo   [ERROR] Frontend build failed!
    echo   Log: %LOG_DIR%\frontend-build.log
    echo.
    echo   === Last 20 lines ===
    powershell -command "Get-Content '%LOG_DIR%\frontend-build.log' | Select-Object -Last 20"
    pause
    exit /b 1
)

start /b "" cmd /c "npx next start -H 0.0.0.0 -p 3000 > "%LOG_DIR%\frontend.log" 2>&1"
echo   Frontend starting...

timeout /t 5 /nobreak >nul

:: ── Verify ──
echo.
echo ============================================

:: Backend check
curl -sf -m 5 http://localhost:8333/api/v1/health >nul 2>&1
if !errorlevel!==0 (
    echo  [OK] Backend:  http://localhost:8333
) else (
    echo  [FAIL] Backend:  http://localhost:8333
)

:: Frontend check
curl -sf -m 5 http://localhost:3000/molchat >nul 2>&1
if !errorlevel!==0 (
    echo  [OK] Frontend: http://localhost:3000/molchat
) else (
    echo  [FAIL] Frontend: http://localhost:3000/molchat
)

echo.
echo  Public: http://psid.aizen.co.kr/molchat
echo.
echo  Logs:
echo    Backend:  %LOG_DIR%\backend.log
echo    Frontend: %LOG_DIR%\frontend.log
echo    Build:    %LOG_DIR%\frontend-build.log
echo ============================================
echo.
echo  Press any key to stop all services...
pause >nul

:: ── Cleanup on exit ──
echo.
echo Stopping services...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8333 " ^| findstr "LISTENING"') do (
    taskkill /PID %%a /F >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":3000 " ^| findstr "LISTENING"') do (
    taskkill /PID %%a /F >nul 2>&1
)
echo Done.
