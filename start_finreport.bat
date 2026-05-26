@echo off
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -NoProfile -File "scripts\start_finreport.ps1"
pause
