# Auto-start watcher for PatternBot (Windows).
# Reads local watcher.env.ps1 (next to this file) if present.

$ErrorActionPreference = "Continue"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root = (Resolve-Path (Join-Path $Here "..\..")).Path
Set-Location $Root

$envFile = Join-Path $Here "watcher.env.ps1"
if (Test-Path $envFile) { . $envFile }

if (-not $env:WATCHER_PY) { $env:WATCHER_PY = Join-Path $Root "venv\Scripts\python.exe" }
if (-not (Test-Path $env:WATCHER_PY)) { $env:WATCHER_PY = "python" }
if (-not $env:WATCHER_INTERVAL) { $env:WATCHER_INTERVAL = "5" }
if (-not $env:WATCHER_CHANNEL) { $env:WATCHER_CHANNEL = "webhook" }
if (-not $env:WATCHER_MODE) { $env:WATCHER_MODE = "SNIPE" }
if (-not $env:WATCHER_HEARTBEAT_INTERVAL) { $env:WATCHER_HEARTBEAT_INTERVAL = "60" }

function Build-Args {
  $a = @("-m","brain.notify.open_orders","--loop","--interval",$env:WATCHER_INTERVAL,
         "--channel",$env:WATCHER_CHANNEL,"--prime","--notify-start","--mode",$env:WATCHER_MODE)
  if ($env:WA_WEBHOOK_URL) { $a += @("--webhook-url", $env:WA_WEBHOOK_URL) }
  if ($env:WA_WEBHOOK_TOKEN) { $a += @("--webhook-token", $env:WA_WEBHOOK_TOKEN) }
  if ($env:MT5_LOGIN) { $a += @("--account", $env:MT5_LOGIN) }
  # Heartbeat only when a gateway URL is known (VPS watchdog).
  $hbUrl = $env:WA_HEARTBEAT_URL
  if (-not $hbUrl -and $env:WA_WEBHOOK_URL -and $env:WA_WEBHOOK_URL.EndsWith("/notify")) {
    $hbUrl = $env:WA_WEBHOOK_URL.Substring(0, $env:WA_WEBHOOK_URL.Length - 7) + "/heartbeat"
  }
  if ($hbUrl -or $env:WA_WEBHOOK_URL) {
    $a += @("--heartbeat","--heartbeat-interval",$env:WATCHER_HEARTBEAT_INTERVAL)
    if ($env:WA_HEARTBEAT_URL) { $a += @("--heartbeat-url", $env:WA_HEARTBEAT_URL) }
    if ($env:WA_HEARTBEAT_TOKEN) { $a += @("--heartbeat-token", $env:WA_HEARTBEAT_TOKEN) }
  }
  return $a
}

Write-Host "[$(Get-Date -Format o)] starting PatternBot watcher"
Write-Host "root=$Root"
Write-Host "py=$($env:WATCHER_PY) channel=$($env:WATCHER_CHANNEL) mode=$($env:WATCHER_MODE)"

while ($true) {
  $argsList = Build-Args
  & $env:WATCHER_PY @argsList
  $code = $LASTEXITCODE
  Write-Host "[$(Get-Date -Format o)] watcher exited code=$code; restarting in 10s"
  Start-Sleep -Seconds 10
}
