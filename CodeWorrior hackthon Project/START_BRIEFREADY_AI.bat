@echo off
title BriefReady AI Server
cd /d "%~dp0"
set "PY_EXE=python"
where python >nul 2>nul
if errorlevel 1 (
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
  )
)
echo Starting BriefReady AI on http://localhost:8000 ...
start "" http://localhost:8000
"%PY_EXE%" -m uvicorn briefready_ai.main:app --host 127.0.0.1 --port 8000
pause
