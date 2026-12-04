@echo off
chcp 65001 >nul
title Channel Translator - Translate
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\run.ps1" translate %*
echo.
pause
