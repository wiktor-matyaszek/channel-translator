@echo off
chcp 65001 >nul
title Channel Translator - Suggest languages
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\app\run.ps1" suggest-languages %*
echo.
pause
