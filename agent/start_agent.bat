@echo off
cd /d "%~dp0"
title Rose job agent
echo ================================================
echo   Rose job agent - leave this window open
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
