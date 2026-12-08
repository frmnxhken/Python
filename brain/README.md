# brain/ — prompt-based news scorer (PLAN-2026-11-20-05)

**Prompt + few-shot only. No fine-tuning, no weight files.** The deployable
piece is a small Python scorer that talks to local Ollama and returns a
**score only** — the EA keeps all execution, lot/SL/TP, blackout and daily
limits (PLAN-2026-11-20-03/-04).

This is **event-level research**, not an EA backtest. There is **no Strategy
Tester equity curve** for this path. Demo forward only; no live deployment.
The frozen baseline `52cb3372828cca11` is untouched.

## Files

| File | Purpose |
|---|---|
| `config.py` | Paths, Ollama host/model, EA-mirroring defaults. Env-overridable. |
| `data.py` | Loaders for `NewsCalendar.csv` (UTF-16) and `XAUUSD_M30.csv`. |
| `heuristic.py` | Deterministic baseline — port of `NewsCalendar.mqh` `Polarity()`/`FundamentalScore()`. |
| `labels.py` | Derive forward 4h/24h XAUUSD return labels with no look-ahead. |
| `prompts/v1.txt` | Versioned prompt + 8 hand-scored few-shot examples. |
| `ollama_client.py` | Stdlib-only `/api/chat` client, `temperature=0`, injectable for tests. |
| `news_scorer.py` | Per-event cached scorer + JSONL audit trail (atomic cache writes). |
| `evaluate.py` | Compare heuristic / random / LLM on the labeled set (accuracy, AUC, coverage). |
| `selftest.py` | Offline verification — no Ollama required. |
| `setup_vps.sh` | Bootstrap swap + Ollama + model on the 2 GB Linux VPS. |
| `lora/` | **EXPERIMENTAL** LoRA preparation (PLAN-06), not adopted; see `lora/README.md`. |
| `data/news_labels.csv` | Generated: 448 high-impact USD events. |
| `data/eval_report.json` | Generated: last evaluation report. |
| `cache/scores_v1.json` | Generated: LLM responses keyed by event. |
| `cache/audit_v1.jsonl` | Generated: raw response, model, prompt version, latency. |

## Local commands (Windows PC, from the project root)

```powershell
.\venv\Scripts\python.exe -m brain.selftest
.\venv\Scripts\python.exe -m brain.evaluate --build-labels --scorers heuristic,random
.\venv\Scripts\python.exe -m brain.evaluate --scorers llm --limit 50   # needs Ollama
```

`--scorers heuristic,random` works with no Ollama. If `llm` is requested and
Ollama is unreachable, evaluation prints `LLM SKIPPED` and still reports the
other scorers — it never fabricates a score.

### Local install status (2026-11-20)

Ollama **v0.40.16** is installed on this Windows PC (`C:\Users\Wahyudi\AppData\
Local\Programs\Ollama\ollama.exe`) and `http://localhost:11434` is reachable.
Tags present: `qwen2.5:1.5b` (986,061,892 bytes — the correct Q4_K_M build) and
`default:latest` (same digest/alias). This matches `config.py`'s default
`OLLAMA_MODEL=qwen2.5:1.5b`, so no env override is needed.

Measured latency on this machine: ~8 s cold start, then ~2.5 s per event
(`cache/audit_v1.jsonl`); a full 448-event run takes roughly 19 minutes.
The 2 GB VPS deployment in `setup_vps.sh` is still pending — the local PC can
run evaluation now, but it does **not** replace the VPS for the bridge topology
in PLAN-2026-11-20-04.

A 10-event smoke run completed successfully (`score`/`bias`/`confidence` parsed
from the model's fenced JSON). Small samples are not meaningful: that run showed
4h AUC 0.476 / 24h AUC 0.313 on n=10. Judge only the full run.

## Label construction

- Source events: `NewsCalendar.csv`, filtered to `currency=USD`, `impact>=2` → **448 events**.
- Entry price: close of the last M30 bar starting at or before the event (pre-event).
- Horizons: 4h = 8 bars, 24h = 48 bars; label = sign of `close[fwd]/close[entry]-1`.
- Base rates: 50.4% up (4h), 51.1% up (24h) — balanced, no class skew.
- No look-ahead: verified `entry_time <= event.time` for every row.

## Baseline finding (important)

On these labels the **production heuristic has essentially no directional edge**:

| Scorer | 4h AUC | 4h acc | 24h AUC | 24h acc |
|---|---|---|---|---|
| Deterministic heuristic | 0.4999 | 0.5025 | 0.5210 | 0.5248 |
| Random (seed 42) | 0.4901 | 0.5208 | 0.4603 | 0.4792 |

The heuristic is net short (257 down / 147 up / 44 neutral), consistent with
the bot's short bias, but does not discriminate up from down. One contributing
quirk faithfully ported from the EA: when `forecast` is `NA`, the EA treats it
as `0.0`, so `surprise = actual - 0` saturates the score to ±1.0. That is a
production behavior, not a scorer bug — it is preserved for a fair comparison.

**Implication:** the LLM must clearly beat ~0.50 AUC to justify adoption. If it
does not, keep the deterministic layer (and rely on blackout/volatility control
rather than directional scoring).

## VPS deployment (2 GB RAM, CPU only)

1. Copy this `brain/` folder plus `venv`-equivalent Python 3 + stdlib to the VPS.
   Only `urllib` is needed at runtime — no `requests`, no numpy, no sklearn.
2. Run `sudo bash brain/setup_vps.sh` — adds 4 GB swap, installs **latest stable
   Ollama** (v0.40.16 as of 2026-11-20; pin with `OLLAMA_VERSION=0.40.16`),
   constrains memory (`OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`,
   `OLLAMA_CONTEXT_LENGTH=2048`), pulls `qwen2.5:1.5b` (≈986 MB, instruct, Q4_K_M)
   and smoke-tests it. Needs ~6 GB free disk. Smaller fallback:
   `OLLAMA_MODEL=llama3.2:1b`. Do not use the distro package — it is usually old.
3. Copy `NewsCalendar.csv` and `XAUUSD_M30.csv` to the paths in `config.py`, or
   set `NEWS_CALENDAR_CSV` / `M30_CSV` env vars.
4. Run the evaluation; inspect `cache/audit_v1.jsonl` for raw outputs and latency.
5. Integrate with the bridge from PLAN-03/-04. **Python returns a score only.**

Do **not** expose Ollama's port to the public internet — no TLS/VPN yet, and
the eventual forwarder carries account/position data over plain HTTP. That is
an accepted dev-only risk; TLS or a VPN is mandatory before real money.

## v1 limits

- Calendar fields only (title, impact, forecast, prev, actual). **No statement text.**
- No labeled FOMC/CPI narrative; labels are derived from price for evaluation.
- A 1.5B Q4 model can classify simple hawkish/dovish direction, not nuanced tone.
  If evaluation shows no edge, the fix is more RAM (4–8 GB → 7B/8B Q4) on a
  separate machine, not a fancier prompt. Never fine-tune on the VPS.

## Experimental LoRA path (PLAN-2026-11-20-06)

The user explicitly requested a LoRA experiment after the full evaluation.
`brain/lora/` contains the prepared dataset builder, QLoRA trainer, held-out
evaluator and dev-only Ollama export. It is **research only, not promoted**:

```powershell
.\venv\Scripts\python.exe -m brain.lora.selftest          # offline, PASS
.\venv\Scripts\python.exe -m brain.lora.build_dataset     # 313 / 135 rows
.\venv\Scripts\python.exe -m brain.lora.train_lora --dry-run
```

Training needs a **separate** `.venv-lora` with CUDA torch (RTX 5050 8 GB here);
see `brain/lora/README.md`. `actual` is blanked in all training prompts to
match pre-release inference. No EA/model/preset change, no live deployment.

## News-only comparison with real article text (PLAN-2026-11-27-01)

`brain/article_feed.py` builds a real article corpus from the 93 captured
VIFX/fxstreet-id URLs by reading the pages' JSON-LD `NewsArticle` blocks
(`articleBody` + `datePublished`). `brain/ai_gateway_news.py` runs the **base**
`Qwen/Qwen2.5-1.5B-Instruct` locally (no LoRA, no retraining) through its chat
template with `temperature=0`, and returns a score + rationale from real article
text. Only articles published strictly before the event time are eligible.

This is report-only research. See `comparison/NEWS_ONLY_README.md` for the
three-step reproduction and `comparison/NEWS_ONLY_REPORT.md` for the full
side-by-side result. No order, EA, threshold, preset or frozen-model change.
