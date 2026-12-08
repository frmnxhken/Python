# Run the full LoRA experiment: train -> evaluate on the temporal holdout.
# Use the isolated ML environment; never the stdlib-only runtime venv.
$ErrorActionPreference = 'Stop'
$LoraDir = $PSScriptRoot
$BrainDir = Split-Path -Parent $LoraDir
$ProjectRoot = Split-Path -Parent $BrainDir
Set-Location $ProjectRoot

$Py = Join-Path $ProjectRoot '.venv-lora\Scripts\python.exe'
if (-not (Test-Path $Py)) { throw "Missing $Py - create .venv-lora first" }
$SelfDir = Join-Path $LoraDir 'self'
New-Item -ItemType Directory -Force -Path $SelfDir | Out-Null

& $Py -c "import torch, transformers, peft, bitsandbytes, accelerate; print('DEPS_OK', torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
if ($LASTEXITCODE -ne 0) { throw 'ML dependencies missing - see brain/lora/README.md' }

Write-Host '=== LoRA TRAIN ==='
& $Py -m brain.lora.train_lora 2>&1 | Tee-Object -FilePath (Join-Path $SelfDir 'train.log')
if ($LASTEXITCODE -ne 0) { throw 'LoRA training failed; see brain/lora/self/train.log' }

Write-Host '=== LoRA EVALUATE ==='
& $Py -m brain.lora.evaluate_lora 2>&1 | Tee-Object -FilePath (Join-Path $SelfDir 'evaluate.log')
if ($LASTEXITCODE -ne 0) { throw 'LoRA evaluation failed; see brain/lora/self/evaluate.log' }

Write-Host "=== DONE ===`nAdapter: $SelfDir\adapter`nReport:  $SelfDir\eval_report.json"
