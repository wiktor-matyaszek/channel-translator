@echo off
chcp 65001 >nul
title Channel Translator - Dubbing
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\app\run.ps1" dub-generate %*
echo.
pause
