@echo off
chcp 65001 >nul
title Channel Translator - Report
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\run.ps1" report %*
echo.
pause
