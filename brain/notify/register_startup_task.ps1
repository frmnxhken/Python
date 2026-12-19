# Registers a Windows Scheduled Task that starts the PatternBot watcher automatically.
# Run in an elevated PowerShell (Run as Administrator):
#   powershell -ExecutionPolicy Bypass -File .\brain\notify\register_startup_task.ps1
#
# Default: AtLogOn of current user (recommended - MT5 runs in a user session).
# Use -AtStartup to run at system boot instead (only if MT5 also runs headless/system).

param(
  [switch]$AtStartup,
  [string]$TaskName = "PatternBot Watcher"
)

$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Cmd = Join-Path $Here "start_watcher.cmd"
if (-not (Test-Path $Cmd)) { throw "missing $Cmd" }

$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$Cmd`""
if ($AtStartup) {
  $trigger = New-ScheduledTaskTrigger -AtStartup
  $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
} else {
  $trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
  $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel LeastPrivilege
}
$settings = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
  -ExecutionTimeLimit (New-TimeSpan -Days 3650) -MultipleInstances IgnoreNew -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Write-Host "Registered task '$TaskName' -> $Cmd"
Write-Host "Trigger: $(if($AtStartup){'AtStartup (SYSTEM)'}else{'AtLogOn ('+$env:USERNAME+')'})"
Write-Host "The watcher will auto-start and the start_watcher.ps1 loop restarts it on crash."
