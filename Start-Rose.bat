@echo off
cd /d "%~dp0RoseAI\ui"
title Rose-bot
echo.
echo   Starting Rose-bot...
echo   Your browser will open automatically. Leave this window open.
echo.
where python >nul 2>&1
if %errorlevel%==0 ( python server.py ) else ( py -3 server.py )
echo.
echo Rose-bot stopped.
pause
