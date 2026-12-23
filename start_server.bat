@echo off
setlocal
chcp 65001 >nul
title GreenLensAI System Launcher

echo ==================================================
echo   GreenLensAI 1.0 - Windows 11 Launcher
echo ==================================================

set "SCRIPT_DIR=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%start_server.ps1"

endlocal
