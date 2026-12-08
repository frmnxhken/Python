# Waits for the Kaggle kernel run to finish, then downloads its output.
# Writes progress lines so the session log shows what happened.
$ErrorActionPreference = 'Continue'
$py = ".\venv\Scripts\python.exe"
$slug = "alvinsetyapranata/expert-advertise"
$dest = ".\kaggle_out"
$deadline = (Get-Date).AddHours(4)

New-Item -ItemType Directory -Force -Path $dest | Out-Null

while ((Get-Date) -lt $deadline) {
    $s = (& $py -m kaggle kernels status $slug 2>&1 | Out-String).Trim()
    Write-Output ("[{0}] status: {1}" -f (Get-Date -Format 'HH:mm:ss'), $s)
    if ($s -match 'COMPLETE|ERROR|CANCEL|FAIL') { break }
    Start-Sleep -Seconds 90
}

Write-Output "=== run finished, downloading output ==="
(& $py -m kaggle kernels output $slug -p $dest 2>&1 | Out-String).Trim() | Write-Output

Write-Output "=== files in $dest ==="
Get-ChildItem $dest -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
    "{0,12}  {1}" -f $_.Length, $_.FullName.Replace((Resolve-Path $dest).Path + '\', '')
}
