@echo off
setlocal
chcp 65001 >nul
title GreenLensAI Setup (Windows 11)

echo ==================================================
echo   GreenLensAI 1.0 - Windows 11 Installer / Setup
echo ==================================================

set "SCRIPT_DIR=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%setup_windows.ps1"

pause
endlocal
