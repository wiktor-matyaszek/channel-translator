@echo off
chcp 65001 >nul
title Channel Translator - Undo translations
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\app\run.ps1" undo %*
echo.
pause
