@echo off
chcp 65001 >nul
title Channel Translator - Install dubbing
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\app\run.ps1" dub-install %*
echo.
pause
