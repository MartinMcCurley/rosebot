@echo off
cd /d "%~dp0"
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo Requesting Administrator rights...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
title Rose job agent ADMIN
echo ================================================
echo   Rose job agent (Administrator)
echo   Watching: %~dp0jobs
echo ================================================
echo.
where python >nul 2>&1
if %errorlevel%==0 (
  python "%~dp0job_agent.py"
) else (
  py -3 "%~dp0job_agent.py"
)
echo.
echo Agent exited.
pause
