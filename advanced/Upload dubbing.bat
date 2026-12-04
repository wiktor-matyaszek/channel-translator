@echo off
chcp 65001 >nul
title Channel Translator - Upload dubbing
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\app\run.ps1" dub-upload %*
echo.
pause
