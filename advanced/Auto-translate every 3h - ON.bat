@echo off
chcp 65001 >nul
title Channel Translator - Schedule on
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\app\run.ps1" schedule-on %*
echo.
pause
