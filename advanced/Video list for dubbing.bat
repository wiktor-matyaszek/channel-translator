@echo off
chcp 65001 >nul
title Channel Translator - Video list
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\app\run.ps1" video-list %*
echo.
pause
