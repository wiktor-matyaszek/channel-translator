@echo off
chcp 65001 >nul
title Channel Translator - Setup
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\run.ps1" setup %*
echo.
pause
