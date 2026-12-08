# brain/lora/ — experimental LoRA scorer (PLAN-2026-11-20-06)

**Research only. NOT adopted, NOT promoted, NOT connected to the EA.** The
production scorer remains the prompt+few-shot `qwen2.5:1.5b` path from
`PLAN-2026-11-20-05`, which was evaluated on 448 events and **not** promoted
(4h AUC 0.4915 / 24h AUC 0.4359 vs heuristic 0.4999 / 0.5210).

This folder exists because a LoRA experiment was explicitly requested. It
reverses the earlier "no fine-tuning in v1" constraint **only for this
experiment**; v1 stays unchanged and deployable.

## Why this is risky (read first)

| Risk | Consequence |
|---|---|
| Only **448 labeled events** | A 1.5B model with LoRA will memorize; treat every result as a hypothesis, not evidence. |
| Labels are *forward returns*, near-random | The heuristic itself has ~0.50 AUC; there may be little learnable signal. |
| Time-ordered, tiny holdout (~134 events) | AUC error bars are large; a 0.55 result can be noise. |
| 2 GB VPS is **inference only** | Training runs on this Windows PC (RTX 5050 8 GB). The VPS never trains. |
| Deployment fields differ from labels | At inference `actual` is NA. The builder blanks it by default to avoid leakage. |

**Adoption gate:** LoRA must beat the heuristic on the untouched temporal
holdout by a clear margin on **both** 4h and 24h AUC, then pass a walk-forward
+ OOS check and a demo forward test. No EA/model/preset change until then.

## Hardware

Detected 2026-11-20: NVIDIA RTX 5050 Laptop, **8 GB VRAM**, 31.3 GB system RAM,
driver 591.84 / CUDA 13.1. QLoRA (4-bit NF4 base + bf16 LoRA) fits comfortably.
The CPU-only 2 GB VPS must keep running the original Q4 inference model.

## Workflow (from the project root)

### 1. Build the dataset — works in the normal venv, no ML deps

```powershell
.\venv\Scripts\python.exe -m brain.lora.build_dataset
```

Writes `brain/lora/data/train.jsonl`, `eval.jsonl` and `manifest.json`.
Default: 24h horizon, 70/30 temporal split, `actual` blanked, score scale 0.5%.

Inspect the dry run before installing anything:

```powershell
.\venv\Scripts\python.exe -m brain.lora.train_lora --dry-run
```

Upper-bound experiment only (NOT deployable): add `--use-actual`.

### Recommended with slow internet: free Colab T4

Measured local bandwidth here is ~150–230 KB/s, so the 2.6 GB CUDA PyTorch
wheel takes hours and Hugging Face model weights are just as slow. Use Colab
instead: only ~1 MB of JSONL goes up and a ~40 MB adapter comes down.

1. Open <https://colab.research.google.com> and upload
   `brain/lora/LoRA_ColabTrain.ipynb`.
2. Runtime → Change runtime type → **T4 GPU**.
3. Cell 2 installs transformers/peft/bitsandbytes (fast in Colab).
4. **Cell 3 mounts Google Drive** and sets `LORA_DRIVE`. Do not skip this:
   checkpoints **and the input files** then survive a runtime recycle.
5. Cell 4 restores inputs from Drive if present; otherwise it prompts you to
   upload `train.jsonl`, `eval.jsonl`, `news_labels.csv` (and `colab_train.py`
   if the script itself was wiped). It prints `{name: exists}` — all three
   must be `True` before cell 5.
6. Cell 5 starts training **in the background**; cells 6–9 stay usable.
   - Cell 6 = progress + last log lines.
   - Cell 7 = download the current `adapter.zip` **at any time** (a partial
     adapter is still usable).
   - Cell 8 = wait for completion; cell 9 = final downloads.
7. Extract `adapter.zip` into `brain/lora/self/adapter/` locally and inspect
   `eval_report.json`. **No adoption unless it clearly beats the heuristic on
   both 4h and 24h AUC.**

**If you disconnect:** checkpoints are written every 20 optimizer steps
(3 kept) to `/content/lora_self/trainer/checkpoint-*`, and both checkpoints and
inputs are mirrored to Drive. Reopen the notebook, re-run cells 2–5: cell 4
restores the inputs from Drive, and the script auto-detects the newest
checkpoint and **resumes** rather than restarting. Cell 7 can pull the partial
adapter before resuming. A `FileNotFoundError: /content/train.jsonl` simply
means cell 4 was skipped (or the runtime was recycled without Drive) — run
cell 4 first; the trainer also searches `/content` and Drive for the files and
prints a clear diagnostic if they are genuinely absent.

`brain/lora/colab_train.py` is self-contained (fp16 for T4, bf16 when
available), uses the same time-ordered 313/135 split and the same prompt v1
format as the local scripts. The local steps below are an alternative if fast
internet is available later.

### 2. Install a separate ML environment (local GPU)

The project `venv/` is stdlib-only; do not pollute it with torch. Free Colab
T4 access can be quota-blocked, so the local RTX 5050 is the fallback.

**pip cannot resume**, and this connection is ~150–230 KB/s, so use the
resumable ranged downloader. It keeps a `.part` file and a `.status.json`
progress file; simply re-run the same command after any interruption.

```powershell
$wheel = "$env:LOCALAPPDATA\Temp\opencode\wheels\torch-2.11.0+cu128-cp312-cp312-win_amd64.whl"
.\.venv-lora\Scripts\python.exe brain\lora\download_wheel.py `
  --url "https://download.pytorch.org/whl/cu128/torch-2.11.0%2Bcu128-cp312-cp312-win_amd64.whl" `
  --out $wheel `
  --sha256 7c78215c3af4f62e63f2b2e360f1722fc719b0853c7ac22666483d9810613a4c
```

Then install the wheel and the remaining (small) packages:

```powershell
.\.venv-lora\Scripts\python.exe -m pip install $wheel
.\.venv-lora\Scripts\python.exe -m pip install -r brain\lora\requirements-lora.txt
.\.venv-lora\Scripts\python.exe -c "import torch;print(torch.cuda.is_available(),torch.cuda.get_device_name(0))"
```

`requirements-lora.txt` lists `torch>=2.6` too, but pip sees the locally
installed wheel and does not re-download it. If the SHA check ever fails,
re-run without `--sha256` (the complete `.part` is renamed as-is) and verify
separately.

### 3. Train

```powershell
.\.venv-lora\Scripts\python.exe -m brain.lora.train_lora
```

Default: base `Qwen/Qwen2.5-1.5B-Instruct`, 4-bit NF4, LoRA r=16/alpha=32 on all
attention+MLP projections, 3 epochs, lr 1e-4, batch 1 × grad-accum 8, max len
1536. Adapter + tokenizer save to the dedicated self-contained directory
`brain/lora/self/adapter/`. Checkpoints are written every 20 steps to
`brain/lora/self/adapter/trainer/checkpoint-*` (3 kept), with a stable
`adapter.zip` + `checkpoint_status.json` next to the adapter.

Checkpoints are **model-only** (`save_only_model=True`): optimizer / scheduler /
RNG states are deliberately skipped because they stalled Trainer on Windows +
transformers 5.23. `trainer_state.json` is still written, so resume works with
a fresh optimizer. The log stays verbose: `step=N ...: training alive` every 5
steps (change with `--progress-every`, 0 = off), and each checkpoint prints
`model checkpoint written`, then `adapter.zip ready ... - resuming training`.
If a checkpoint is ever interrupted before `trainer_state.json` exists, it is
skipped automatically on resume. For a hard-to-identify stall, set
`$env:LORA_FAULT_DUMP_SECONDS='120'` to get a Python stack every 2 minutes.

**Resuming an interrupted local run** (or a checkpoint downloaded from Colab):
copy the checkpoint folder into `brain/lora/self/adapter/trainer/` and pass it
explicitly — otherwise the newest one is auto-detected:

```powershell
.\.venv-lora\Scripts\python.exe -m brain.lora.train_lora `
  --resume brain\lora\self\adapter\trainer\checkpoint-40
```

The checkpoint must come from the same base model and LoRA config (defaults
above). A Colab `paged_adamw_8bit` optimizer state may not load on a different
package version; if it errors, note the step and restart locally from scratch
or use `--resume` with `--quant none` only if memory allows.

### 4. Evaluate on the held-out temporal split

```powershell
.\.venv-lora\Scripts\python.exe -m brain.lora.evaluate_lora --adapter brain\lora\self\adapter
```

Compares LoRA vs the deterministic heuristic on the same eval rows and writes
`brain/lora/self/eval_report.json`. If it does not clearly beat the
heuristic on both horizons, stop here — do not export or deploy.

### 5. Optional dev export to Ollama

```powershell
.\.venv-lora\Scripts\python.exe -m brain.lora.export_ollama --adapter brain\lora\self\adapter
ollama create qwen-news-lora:dev -f brain\lora\self\merged\Modelfile
```

### Offline verification

```powershell
.\venv\Scripts\python.exe -m brain.lora.selftest
```

## Files

| File | Purpose |
|---|---|
| `build_dataset.py` | 448 labels → temporal train/eval JSONL in Qwen chat format. |
| `train_lora.py` | QLoRA training with resumable checkpoints; `--dry-run` works without torch. |
| `evaluate_lora.py` | Held-out comparison vs heuristic; writes JSON report. |
| `export_ollama.py` | Merge adapter, write Modelfile (dev only). |
| `colab_train.py` | Self-contained Colab QLoRA train + eval, Drive checkpoint/resume (slow-internet path). |
| `LoRA_ColabTrain.ipynb` | 9-cell Colab runbook: Drive, upload, background train, progress, partial download, resume. |
| `selftest.py` | Offline dataset/CLI checks. |
| `self/` | Self-contained LoRA output directory: `adapter/`, `merged/`, `eval_report.json`. |
| `download_wheel.py` | Resumable HTTP-range downloader for the 2.6 GB CUDA torch wheel. |
| `requirements-lora.txt` | Separate ML environment requirements. |

## Non-negotiables

- Python returns a **score only**; the EA keeps execution, lots, SL/TP, blackout,
  daily limits and all authority (PLAN-03/-04).
- No EA, MQL5 include, preset or frozen model `52cb3372828cca11` changes.
- No fine-tuning on the 2 GB VPS; no cloud API; no statement text in v1.
- Demo forward only. No live deployment without a separate, explicit decision.
