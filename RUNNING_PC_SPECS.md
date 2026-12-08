# PC specifications for running MT5 + the bot

Scope of "the bot" in this document:

1. **MT5 terminal + `PatternBot.mq5`** — the validated EA (frozen model `52cb3372828cca11`).
2. **MT5 terminal + `PhaseEBridge.mq5`** — the external-AI bridge EA (log-only by default).
3. **Python side** — `brain/bridge/forwarder.py` + `decision_service.py` (score/hint only) and,
   for offline news scoring, base `Qwen/Qwen2.5-1.5B-Instruct` on this PC.

Nothing here authorises live trading. The validated path stays demo forward test only.

---

## 1. Measured machine (this PC, 2026-11-27)

| Item | Measured value |
|---|---|
| Manufacturer / model | ASUSTeK ROG Zephyrus G14 GA403UH |
| CPU | AMD Ryzen 9 270, **8 cores / 16 threads**, up to 4.0 GHz |
| RAM | **31.3 GB** |
| GPU | NVIDIA GeForce RTX 5050 Laptop GPU (8 GB) + AMD Radeon 780M iGPU |
| OS | Windows 11 Home Single Language, build 10.0.26200 |
| Disks | C: 387.7 GB (136.4 GB free), D: 535.9 GB (279.5 GB free) |
| MT5 terminal | **5.0.0.6295** (`C:\Program Files\MetaTrader 5\terminal64.exe`) |
| Python (both venvs) | **3.12.10** |
| `venv` | numpy 2.5.5, scikit-learn 1.9.1, MetaTrader5 package 5.0.6231 |
| `.venv-lora` | torch 2.11.0+cu128, transformers 5.23.0, CUDA available |
| Base model on disk | Qwen2.5-1.5B-Instruct snapshot **2.89 GB** (HF cache) |
| Environment sizes | `.venv-lora` 4.72 GB, `venv` 0.39 GB, LoRA artifacts 0.22 GB |
| Project data | research CSVs 4.8 MB, brain data 0.7 MB, comparison 0.2 MB |

This machine comfortably exceeds the full-stack requirement. It is a **laptop**, so power and
sleep settings matter more than raw CPU speed for a 24/7 demo forward test.

---

## 2. Requirement profiles

### Profile A — EA only (`PatternBot.mq5`, no AI gateway)

The MQL5 EA contains the frozen model as static arrays. No Python, no model download and no
network service are needed at runtime.

| Resource | Minimum | Recommended |
|---|---|---|
| CPU | 2 cores, x86-64 | 4 cores |
| RAM | 4 GB | 8 GB |
| Free disk | 2 GB (terminal + history + logs) | 10 GB |
| GPU | none | none |
| OS | Windows 10/11 64-bit with MT5 build 6295 or newer | same |
| Network | stable broker connection, low latency to demo server | wired/Ethernet |
| Uptime | terminal logged in during trading hours | 24/7 with sleep disabled |

### Profile B — Full Phase E stack (MT5 + bridge EA + Python hint service + base Qwen)

This is the profile selected on 2026-11-27: base Qwen runs **on this PC**, not the 2 GB VPS.

| Resource | Minimum | Recommended | Measured here |
|---|---|---|---|
| CPU | 4 cores / 8 threads | **8 cores / 16 threads** | 8 / 16 |
| RAM | **16 GB** (model fp32 ≈ 6 GB + MT5 + Python + OS) | **32 GB** | 31.3 GB |
| Free disk | 15 GB | 30 GB+ | 415.9 GB across C:/D: |
| GPU | none — CPU inference is validated | RTX 5050 8 GB is available but **not used** by the current scorer | RTX 5050 8 GB |
| OS | Windows 10/11 64-bit | Windows 11 + MT5 5.0.0.6295 | Windows 11 |
| Python | 3.12 in two separate venvs | same | 3.12.10 |
| Model cache | 2.89 GB for Qwen2.5-1.5B-Instruct | keep HF cache on SSD | C: user cache |
| Network | stable MT5 connection; article fetch only when rebuilding corpus | wired/Ethernet, static local path for JSON bridge | — |
| Uptime | PC must stay on with MT5 + forwarder running | plugged in, sleep/hibernate off, auto-update reboots off, UPS | laptop — plug in |

**Why 16 GB minimum:** the scorer loads the 1.5B model in `float32` on CPU
(≈ 6 GB weights) plus tokenizer/KV-cache overhead, MT5 and the Python forwarder. An 8 GB
machine would need quantisation (int8/4-bit or Ollama Q4), which changes outputs and is
**not validated** for this project. The 2 GB VPS cannot host this model.

**Latency reality (measured):** single-event CPU inference ≈ **24–37 s**; batched 8 events ≈
**80–90 s** (≈ 10–11 s/event) with 8 threads and 1,800-char article cap. That fits a closed
M30-bar cadence, but a burst of many events can accumulate lag. Decision files older than
`MaxDecisionAgeSec` (default 120 s) are rejected, so the service must keep up.

### Profile C — Research / retraining (optional, not needed to run the bot)

Only needed if a deliberate, controlled challenger model is requested through the full gate.

- `.venv-lora` with CUDA torch 2.11.0+cu128, 8 GB GPU (RTX 5050 here) or free Colab T4.
- Additional 4.7 GB for the torch environment, 0.22 GB LoRA artifacts, ~5 GB scratch for
  datasets. Never retrain the frozen baseline without the promotion gate.

---

## 3. Software layout on the running PC

| Component | Version / path | Purpose |
|---|---|---|
| MT5 terminal | 5.0.0.6295, `C:\Program Files\MetaTrader 5\terminal64.exe` | hosts EAs, demo account, history |
| EA (validated) | `MQL5\Experts\PatternBot.mq5` / `.ex5` | frozen model, quorum, SNIPE, guards |
| EA (bridge) | `MQL5\Experts\PhaseEBridge.mq5` / `.ex5` | snapshot writer + hint validator, `AIMode=0` default |
| Light venv | `venv\` (Python 3.12.10) | forwarder, decision service, parity, research data |
| ML venv | `.venv-lora\` (Python 3.12.10, torch/transformers) | **offline** base-Qwen news scoring only |
| News corpus | `brain\data\news_articles.csv` | real article bodies + publish times (no look-ahead) |
| Score cache | `brain\data\cache\article_scores_article_v1.json` | deterministic scores, reused by fusion |
| Fusion scores | `comparison\news_only_predictions.csv` | cached AI news scores consumed by the bridge |
| JSON bridge | `MQL5\Files\snapshot_<seq>.json` → `decision_<seq>.json` | score/hint only; no price/lot/SL/TP |
| Logs | `MQL5\Files\PhaseEBridge.csv`, agent logs, `changelog.md` | audit trail |

Note: in the current fusion implementation the **24/7 forwarder runs in the light `venv`** and
reads cached news scores from `comparison/news_only_predictions.csv`. The heavy `.venv-lora`
and the model are only needed to (re)build those scores offline. Events absent from the cache
produce **no decision → no entries** (fail-closed). Live per-bar article scoring is not yet
implemented or validated.

---

## 4. Operational requirements for a demo forward test

1. **Power/uptime:** plug the laptop in, disable sleep/hibernate and lid-close sleep, disable
   automatic reboot from Windows Update during market hours. A UPS is recommended.
2. **MT5:** log in to the **demo** account only; keep the terminal running with XAUUSD M30
   chart and `PhaseEBridge` attached; never attach to a live account.
3. **Inputs:** `AIMode=0` (log only) until the fusion gate passes; `LiveTrading=false`;
   `InpMagic=123459`; `InpFillingMode=1` (FOK); `MinStopDistancePoints=0` (legacy).
4. **Fail-closed checks:** missing/stale/low-confidence decision ⇒ no entries. Verify the log
   shows `AI_FUSION`, `AI_LOG_ONLY` and no `AI_PENDING_SET` while `AIMode=0`.
5. **Broker constraints:** XAUUSD min/step lot 0.1/0.1; FOK filling required; account margin
   mode is HEDGED. Spread cap and daily cap remain EA-side vetoes.
6. **Security:** the local HTTP/VPS path carries account/position data in plain HTTP — dev-only
   risk. Add TLS or a VPN before any real money. Never expose Ollama/forwarder publicly.
7. **Backups:** preserve `PatternModel.mqh` hash `52cb3372828cca11` and `PatternModel-old.mqh`;
   copy `PhaseEBridge.csv` and agent logs before each new run.

---

## 5. What is explicitly NOT required

- No GPU for the validated EA or for the current CPU-based news scorer.
- No VPS for the base Qwen model — this PC was the chosen runtime.
- No LoRA/fine-tuning: the Kaggle adapter was rejected (AUC 0.500/0.500, constant `-1.0`).
- No change to the frozen model, thresholds, presets or `PatternBot.mq5` for this work.
- No live deployment; demo forward test only.
