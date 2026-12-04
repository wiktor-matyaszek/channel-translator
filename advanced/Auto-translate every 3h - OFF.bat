@echo off
chcp 65001 >nul
title Channel Translator - Schedule off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\app\run.ps1" schedule-off %*
echo.
pause
