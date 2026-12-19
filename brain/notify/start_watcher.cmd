@echo off
setlocal
REM Wrapper for start_watcher.ps1 (use this for Task Scheduler / Startup folder).
set "HERE=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%HERE%start_watcher.ps1"
