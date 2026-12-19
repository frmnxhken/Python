# PLAN.md — PatternBot plan log

Plans only. **Nothing in this file has been implemented** unless a plan's status says `DONE`.
Each plan is keyed by the date/time it was agreed and tagged with a phase. Saved
2026-11-20 07:51:33.

## Index

| ID | Datetime | Phase | Plan | Status |
|---|---|---|---|---|
| `PLAN-2026-11-20-01` | 2026-11-20 07:31 | Phase D | News + guard validation re-run after CSV loader fix | `PARTIAL` (2026-12-02) - news-only 3,258.75 USD completed; guard/tight/demo still pending |
| `PLAN-2026-11-20-02` | 2026-11-20 07:45 | Phase E-0 | Broker minimum stop distance input | `DONE` (2026-11-27) — code + presets + compile PASS; tester validation pending |
| `PLAN-2026-11-20-03` | 2026-11-20 07:50 | Phase E | External AI brain (JSON bridge EA) | `CODE BUILT` (2026-11-27) — compile PASS, round-trip PASS; demo forward pending |
| `PLAN-2026-11-20-04` | 2026-11-20 08:04 | Phase E | VPS hosting + local forwarder (HTTP) for the AI brain | `CODE BUILT` (2026-11-27) — local mode verified; VPS deployment pending |
| `PLAN-2026-11-20-05` | 2026-11-20 09:45 | Phase E-L1 | Prompt-based news scorer on the VPS (no weight training) | `CODE BUILT` — offline selftest PASS; full eval done, NOT promoted |
| `PLAN-2026-11-20-06` | 2026-11-20 14:25 | Phase E-L2 | LoRA fine-tuning (research only; local GPU → Colab T4 due to slow internet) | `CODE BUILT` — dataset + local/Colab scripts ready, disconnect-safe checkpoints/resume; training pending |
| `PLAN-2026-12-04-02` | 2026-12-04 14:28 | Baseline | Demo-forward preset for real-time validated baseline | `READY (DEMO ONLY)` - `PatternBot_DemoForward_Baseline.set`; no live/cash use |
| `PLAN-2026-12-19-01` | 2026-12-19 | Phase F (candidate) | Fibonacci retracement + harmonic (XABCD/PRZ) pattern layer — scan-first, no baseline change | `PROPOSED` — plan only, not implemented |

---

## `PLAN-2026-11-20-01` — Phase D: news + guard validation re-run

**Status:** `PARTIAL` (2026-12-02) — one completed news-only run; guard-ON, tight-limit and demo forward still pending.

**Context.** The 2026-11-19 16:20 / 16:27 / 16:30 runs were VOID: news loaded `events 0`,
the regression used the wrong modeling/window, and the guard run had `Scalp : ON`.
`NewsCalendar.mqh` was fixed (7-field CSV parser + 4-way file lookup + diagnostic),
`PhaseD_News_Guard.set` was corrected (`EnableScalp=false`, own log file), `PatternBot.set`
was re-neutralized, and both EAs were recompiled 0 errors / 0 warnings.

### Steps (manual, in MT5)

1. Reselect the Expert (another EA → PatternBot) or restart MT5 to clear the cached `.ex5`.
2. Tester Settings: XAUUSD M30, **Modeling = "Every tick"** (generated ticks, not real ticks),
   From `2026-08-01`, To `2026-11-18`, deposit **$1,000**. Always **click Load** on the preset.
3. **Regression first:** `PatternBot_Snipe_LegacyRisk_Regression.set` → must reproduce exactly
   **1,831.42 USD**, 100 SELL decisions, 15 trades, first banner timestamp `2026.08.01`.
   The older `PatternBot_Snipe_GuardOFF_Regression.set` has `0.5 / 5.0` risk caps and
   returns 2,040.22 USD, so it is not the baseline regression.
4. **News only:** `PhaseD_News_Only.set` → banner `News : ON  events >0  source CSV  curr USD`;
   tester log `NEWS CSV LOAD: NewsCalendar.csv rows=3714 source=COMMON/UNICODE`;
   `PatternBot_News.csv` must contain `NEWS_SCORE`, `NEWS_BLACKOUT_START` / `NEWS_BLACKOUT_END`,
   `NEWS_BLOCK`, and `PENDING_REMOVED ... news_blackout`.
   **2026-12-02:** one completed run, **3,258.75 USD**, 1,285 decisions (799 SELL / 486 BUY),
   51 trades (19 TP / 32 SL), 236 `daily_loss_halt` SKIPs, banner correct, news events 3714.
   Candidate only; three earlier news attempts were stopped and are not results.
5. **News + guard:** `PhaseD_News_Guard.set` → banner `Core : ON`, `Scalp : OFF`,
   `BaselineGuard: ON`, news events > 0, thresholds `0.55/0.45` with no `(OVERRIDE)`,
   hash `52cb3372828cca11`. Output file `PatternBot_NewsGuard.csv`.
   **Not run yet** (no completed run in `20261201.log` / `20261202.log`).
6. Demo forward test only. **No live deployment.** Phase D stays unpromoted.

### Acceptance gate

The regression must pass before any news run is trusted. Any run showing `events 0` is a plain
baseline regression, **not** a Phase D test.

**Run review (2026-12-04).** `20261201.log` / `20261202.log` contain one completed news-only
run: 3,258.75 USD on $1,000, 1,285 decisions (799 SELL / 486 BUY), 51 trades (19 TP / 32 SL:
35 SELL = 12 TP / 23 SL, 16 BUY = 7 TP / 9 SL), 248 pending set / 369 failed, 236
`daily_loss_halt` SKIPs, 109 `NEWS_BLOCK`, 77 blackout start/end, and no Phase C guard events.
It used `MaxTotalLots=0.5` / `MaxDailyLossPct=5.0`, not the legacy 0/0 baseline risk, so it is
not directly comparable to 1,831.42. The 08:07 guard-OFF/news-OFF repeat returned the known
2,040.22 drift (old 0.5/5 preset). The other news starts were manually stopped. **Candidate
only - not promoted.** Guard-ON, tight-limit and demo forward remain pending.

---

## `PLAN-2026-11-20-02` — Phase E-0: broker minimum stop distance

**Status:** `DONE` (2026-11-27) — code, presets and compile PASS. Tester validation still pending:
default `0` must reproduce 1,831.42 / 4,189.76 exactly; any nonzero value is a new
configuration requiring full walk-forward + OOS validation.

**Agreed decisions (2026-11-20):**
- Default `0` = **legacy** behavior, so the validated baseline reproduces exactly.
- Scope = **pending price + SL/TP floor** (not one or the other).
- Ordering: apply the min-points adjustment to the pending price **first**, then derive SL/TP
  from that final price.

### Problem

`PlacePending()` in `PatternBot.mq5` clamps the pending limit to just 1 point from market
(`tick.ask - point` / `tick.bid + point`). The broker requires roughly 200 points, so orders
are rejected with `[Invalid price]` — e.g. `2026.08.04 17:30:00 failed sell limit 0.1 XAUUSD
at 4083.72 sl: 4093.72 tp: 4053.72 [Invalid price]`. `SYMBOL_TRADE_STOPS_LEVEL` is never read.

### Implementation plan

1. New input in group 2 (RISK & SAFETY):
   ```mql5
   input int MinStopDistancePoints = 0;  // 0=legacy; >0 = min distance in points
   ```
   Default `0` must skip the broker property query entirely — using
   `max(0, SYMBOL_TRADE_STOPS_LEVEL)` would still change the baseline.
2. Helper:
   ```mql5
   int MinStopPoints()
   {
      if(MinStopDistancePoints <= 0) return 0;
      return (int)MathMax((double)MinStopDistancePoints,
                          SymbolInfoInteger(trade_symbol, SYMBOL_TRADE_STOPS_LEVEL));
   }
   ```
3. `PlacePending()` — exact order of operations:
   1. raw price from `PF_BbMid()` ± `dist_points * point`
   2. apply the min clamp: BUY LIMIT cap at `tick.bid - n*point`; SELL LIMIT floor at
      `tick.ask + n*point` (opposite side of the spread — the 50-point spread is why
      `bid + 1 point` lands below the ask and is rejected)
   3. `NormalizeDouble(price, digits)`
   4. floor `sl_dist` / `tp_dist` to `n*point` if below
   5. **then** `sl = price ∓ sl_dist`, `tp = price ± tp_dist`
   6. **then** `EffectiveLot(price, sl)`, `CostOK(...)`, `OrderSend`
   With `n == 0`, keep the exact current expressions untouched.
4. `OpenMarket()` — same SL/TP distance floor; covers core, scalp and hedge SL/TP.
5. Presets — add `MinStopDistancePoints=0` explicitly to **all** tester presets (98 → 99 inputs)
   so a `Load` cannot leak stale values.
6. Banner: `Min stop : 0 points (LEGACY)` vs `Min stop : 200 points (broker min ...)`.
   Include the distances used in `PENDING_FAILED` logging.
7. Recompile both EAs → 0 errors / 0 warnings; reselect Expert in MT5.

### Verification

- Default `0` → **1,831.42 USD** OOS and **4,189.76 USD** in-sample reproduce exactly.
- `200` → `[Invalid price]` lines disappear; label as a new configuration requiring full
  walk-forward + OOS validation before any promotion.
- Feature/parity is unaffected (execution-only).
- `EffectiveLot()` derives size from SL distance: with `UseRiskPercent=true`, widening SL
  shrinks lots. Validated configs use `UseRiskPercent=false`, so they are unaffected.

### Implemented (2026-11-27)

- `PatternBot.mq5`: `MinStopDistancePoints` added to input group 2; `MinStopPoints()` returns
  `0` immediately at the default (no broker query), otherwise
  `max(input, SYMBOL_TRADE_STOPS_LEVEL)`.
- `PlaceSnipePending()`: price clamped **first** — BUY LIMIT at `bid - n*point`, SELL LIMIT at
  `ask + n*point` (opposite side of the spread); legacy `ask - point` / `bid + point`
  expressions are used verbatim at `n == 0`. SL/TP distances floored to `n*point` **after**
  the final price is set, then SL/TP and `EffectiveLot()`/`CostOK()` derived from it.
- `SendOrder()`: same SL/TP distance floor for market entries (core/scalp/hedge).
- `PENDING_FAILED` rows now carry `min_stop`, `sl_dist`, `tp_dist`, `price`; the OnInit banner
  prints `Min stop : N points (LEGACY | broker min M)`.
- All 25 PatternBot tester presets (including the UTF-16 auto-saved `PatternBot.set`) got an
  explicit `MinStopDistancePoints=0`: complete presets now have 99/99 keys, no CRCRLF.
- Compile: 0 errors / 0 warnings. Frozen model `52cb3372828cca11`, features, parity and all
  vote/threshold logic untouched. No tester run has been done yet.

---

## `PLAN-2026-11-20-03` — Phase E: external AI brain via local Ollama + JSON bridge

**Status:** `CODE BUILT` (2026-11-27) — thin EA, decision service and forwarder implemented;
compile / selftest / round-trip PASS. Demo forward test still pending. **No live deployment.**

### Implemented (2026-11-27)

- `MQL5/Experts/PhaseEBridge.mq5` (+ `.ex5`): writes `snapshot_<sequence>.json` atomically on
  each closed M30 bar (schema, symbol, bar, candle, per-TF frozen-model P(up), news events,
  account, positions, spread, min-stop). Polls `decision_<sequence>.json`, validates
  schema/sequence/bar/age/confidence, and executes a SNIPE-style BUY/SELL LIMIT with magic
  `123459`, fixed SL/TP, spread check, daily cap and `MinStopDistancePoints`. Fail-closed.
  Compile: **0 errors / 0 warnings**.
- `brain/bridge/decision_service.py`: scores news events with the Kaggle QLoRA outputs
  (`results/lora_self/predictions.json`), emits the contract decision JSON, optional
  `--live-adapter` for uncached events. `--selftest` PASS.
- `brain/bridge/forwarder.py`: file watcher, no re-send per sequence, local or VPS HTTP
  (`--vps-url` + token), fail-closed. Synthetic round-trip PASS.

**Agreed decisions (2026-11-20):**
- Bridge: **JSON files now** for fast development; sockets/named pipes deferred to a future version.
- LLM host: **local model via Ollama** (offline, no API key, no per-call cost).
- Execution: **EA keeps authority** — Python returns a score only, never an order.
- Hosting: the Ollama brain runs on a **Linux VPS**, the EA stays on the **Windows PC with MT5**.
  They are joined by a **local forwarder over HTTP** — see `PLAN-2026-11-20-04`. The EA-side file
  contract in this plan is unchanged; the forwarder simply makes the VPS look like a local file
  writer.

### Structural decision

Create a **new thin EA** (`PhaseEBridge.mq5`) rather than modifying `PatternBot.mq5`, so the
validated baseline and the Phase D work stay frozen. Reuse the existing feature/order helpers.

### MT5 side — bridge EA

- On each new **closed M30 bar**, write a snapshot JSON atomically (temp file → rename).
- On a timer, read the decision JSON, validate it, and execute via the existing `PlacePending()`.
- v1 scope: **core layer only** (magic 123456), SNIPE-style pending limits; no scalp, no hedge.
  Keep blackout, spread filter, daily limits and `MinStopDistancePoints` active.
- Python never supplies price or volume — only `{direction, confidence}`. All lot sizing,
  SL/TP and broker rules stay in the EA.
- Fallback when the brain is unavailable: **halt new entries**. A deterministic fallback
  switch may be added later.

### Snapshot JSON (EA → Python)

```
schema, symbol, bar_time, bar_epoch, sequence
candle         : open, high, low, close, volume
features       : M30 / H1 / D1 / W1 → 12 values each
technical      : per-TF P(up), current quorum vote
news           : Phase D event list (time, currency, impact, title, forecast, prev, actual)
account        : balance, equity, free-margin %
positions      : ticket, type, volume, profit
spread_points, min_stop_points
```

### Decision JSON (Python → EA)

```
schema, in_response_to (sequence), bar_epoch,
direction  : BUY | SELL | NONE
confidence : 0..1
fundamental_score, rationale, model, prompt_version, created_epoch
```

EA rejects a decision if the sequence is stale, the bar does not match, the timestamp is too
old, or confidence is below the input threshold.

### Python brain (`brain/`)

- `main.py` — poll for a new `sequence`, process, write decision atomically.
- `ollama_client.py` — local Ollama `/api/chat`, `temperature=0`, structured JSON output,
  versioned prompt.
- `news_scorer.py` — score FOMC statement tone, CPI/PPI surprise context, etc.; **cache per
  event** so the same statement is scored once.
- `prompts/v1.txt` — versioned prompt stored in the repo.
- Logs: raw LLM response, prompt version, model, latency, decision — keyed by `sequence`.

### Known trade-offs

- **No Strategy Tester for the AI layer** — the tester has no network/LLM. The validated
  4,189.76 / 1,831.42 numbers cover only the deterministic path. The AI path can only be
  validated by demo forward testing.
- Latency: LLM calls take seconds; with 2-bar pending expiry, stale decisions must be discarded.
- Determinism: `temperature=0`, versioned prompts, logged raw responses.
- Failure mode: if the service is down, halt new entries — never trade on a stale decision.

### Order of work

1. `PLAN-2026-11-20-01` (Phase D validation) complete.
2. `PLAN-2026-11-20-02` (minimum stop distance) — prerequisite for the bridge EA.
3. Build `PhaseEBridge.mq5` + `brain/` (with `PLAN-2026-11-20-04` hosting), then demo forward test.
   **No live deployment.**
4. Future version: add TLS/VPN, then replace the JSON bridge with sockets/named pipes for pipelining.

---

## `PLAN-2026-11-20-04` — Phase E: VPS hosting + local forwarder (HTTP)

**Status:** `CODE BUILT` (2026-11-27) — `brain/bridge/forwarder.py` implements both the local
in-process mode (verified end-to-end) and the `--vps-url` + shared-token HTTP mode. VPS
deployment, TLS/VPN and demo forward test are still pending.

**Agreed decisions (2026-11-20 08:04):**
- Brain host = **Linux VPS** (already provisioned; Ollama model TBD).
- EA host = **Windows personal computer** running the MT5 terminal.
- Link = **plain HTTP for now** (no VPN/TLS in this version — see accepted risk below).
- Transport = **local forwarder on the Windows PC** moving JSON between `MQL5\Files` and the VPS.
- This is a deployment detail of `PLAN-2026-11-20-03`; the EA file contract there is unchanged.

### Process layout

```
[Windows PC]                                   [Linux VPS]
 MT5 + PhaseEBridge.mq5                        HTTP server (FastAPI/Flask)
   |  writes snapshot_*.json                     |  POST /decision (snapshot + token)
   v                                             v
 MQL5\Files  <--- local Python forwarder --->  HTTP  ---> Ollama (localhost:11434)
   ^  reads decision_*.json                      |  returns decision JSON
   |                                             v
 EA validates + executes                       model TBD (see sizing note)
```

1. **EA (Windows):** unchanged from `PLAN-2026-11-20-03` — writes snapshot JSON atomically, polls
   for decision JSON, validates sequence/bar/age/confidence, executes locally.
2. **Local forwarder (Windows, Python):**
   - Watches `MQL5\Files` for a new `snapshot_<sequence>.json`.
   - `POST` it to `http://<vps-ip>:<port>/decision` with a shared-secret header.
   - Writes the response back as `decision_<sequence>.json` atomically (temp → rename).
   - Hard timeout (e.g. 30 s); on timeout/error write **no** decision so the EA halts entries.
   - Cache by `sequence` — never re-send the same snapshot (avoids duplicate LLM cost).
   - Log request/response/status locally, keyed by `sequence`.
3. **Brain service (VPS):**
   - HTTP endpoint `POST /decision`, validates token, calls Ollama `/api/chat` (`temperature=0`,
     structured JSON, versioned prompt), returns the decision JSON from `PLAN-2026-11-20-03`.
   - Reuse `news_scorer.py` with per-event caching so a given FOMC/CPI item is scored once.

### Accepted risk — plain HTTP (dev only)

- **No encryption:** snapshots contain balance, equity and open positions; decisions cross the
  public internet in clear text. Anyone on the path can read or tamper with them.
- **Mitigations in this version:** shared-secret header, allow only the EA's public IP, never
  accept raw orders (score only), and EA-side stale/invalid rejection.
- **Before any real-money use:** add TLS (Caddy + Let's Encrypt) or switch to a VPN
  (Tailscale). Do not treat plain HTTP as production-safe.

### Operational constraints

- **Windows PC must stay on with MT5 running 24/7** — the VPS being always-on does not help if
  the terminal sleeps/restarts. Disable sleep/hibernation; consider auto-restart of the terminal.
- VPS is always-on; Ollama must be running and the chosen model pulled.
- Link/brain down → no fresh decision → EA halts new entries (already in `PLAN-2026-11-20-03`).
- LLM latency (seconds) vs 2-bar pending expiry: stale decisions are discarded.

### Ollama model sizing (TBD by user)

- Rule of thumb: 7B/8B Q4 quant ≈ 6–8 GB RAM; 14B Q4 ≈ 10–12 GB. Pick after confirming VPS
  RAM/CPU. Bigger models reason better on FOMC tone but add latency and cost nothing extra besides
  hardware.

### Verification

- JSON round-trip PC → VPS → PC with a synthetic snapshot.
- Reject stale sequence / wrong bar / too-old timestamp / low confidence.
- Kill the forwarder or brain → confirm EA opens no new entries.
- Demo forward test only. **No live deployment.** The AI path has no Strategy Tester equity curve.

### Order of work

1. `PLAN-2026-11-20-01` (Phase D validation) complete.
2. `PLAN-2026-11-20-02` (minimum stop distance) — prerequisite for the bridge EA.
3. `PLAN-2026-11-20-03` EA + `brain/`, deployed per this plan. Demo forward test only.
4. Future: TLS/VPN, then sockets/named pipes for pipelining.

---

## `PLAN-2026-11-20-05` — Phase E-L1: prompt-based news scorer on the VPS

**Status:** `CODE BUILT` (2026-11-20 10:05) — offline harness complete, selftest PASS;
Ollama evaluation on the VPS and integration with PLAN-03/-04 still pending. See `brain/README.md`.

**Agreed decisions (2026-11-20 09:45):**
- **Prompt + few-shot only.** Use a pretrained instruct model via Ollama; **do not fine-tune weights**.
- **No labels exist yet** — derive them from M30 price history for *evaluation only*.
- VPS hardware: **CPU only, 2 GB RAM** (confirmed). This is the binding constraint.

### Hardware reality — read before choosing a model

- 2 GB total RAM must cover the OS, Python, Ollama and the model. Realistic ceiling is a **1–1.5B Q4
  model**: `qwen2.5:1.5b` (~986 MB, instruct, Q4_K_M default) or `llama3.2:1b` (~0.7 GB).
  Use the canonical short tags — they pull reliably. A 7B/8B Q4 (~4–5 GB) and a 3B Q4 (~2 GB)
  **will not fit**.
- Add **2–4 GB swap** so a burst does not OOM-kill Ollama. Expect slow inference (seconds to tens
  of seconds) — acceptable only because decisions are cached per event.
- **Quality caveat:** a 1.5B model can classify hawkish/dovish/neutral and score a simple range, but
  it cannot reliably interpret nuanced FOMC statement tone. If evaluation shows no edge, the fix is
  **more RAM (4–8 GB for a 7B/8B Q4)**, not a fancier prompt. The Windows PC has ~32 GB RAM, so a
  future option is to host a larger model there and keep the VPS as a relay — but that changes the
  agreed topology and needs a new decision.

### Two data gaps to close

1. **No labels.** `NewsCalendar.csv` has 3,714 events (`time, currency, impact, title, forecast,
   prev, actual`) but no outcome. Build a labeled evaluation set from M30 history: for each HIGH USD
   event, label the sign of the forward **4 h and 24 h XAUUSD return**, with a 1 h embargo/purge so
   no future price leaks into the event.
2. **No statement text.** The CSV has titles and numbers, not the FOMC statement or CPI release
   text. **v1 scope is calendar fields only** (title, impact, forecast, prev, actual). Scoring actual
   statement text is a later stage requiring a text feed — do not promise it in v1.

### Implementation (prompt scorer, no training)

1. `brain/ollama_client.py` — local Ollama `/api/chat`, `temperature=0`, structured JSON output.
2. `brain/prompts/v1.txt` — versioned prompt with **6–10 hand-scored few-shot examples**
   (CPI beat/miss, NFP, FOMC headline, etc.). Prompt version logged with every decision.
3. `brain/news_scorer.py` — deterministic cache keyed by event id (time+currency+title) so each
   event is scored **once**; output `{score -1..+1, hawkish/dovish/neutral, confidence, rationale}`.
4. `brain/main.py` — polling loop per `PLAN-2026-11-20-03/04`; audit log of raw response, model,
   prompt version, latency and decision keyed by sequence.
5. No weight files, no training loop, no GPU dependency.

### Evaluation (offline, not an EA backtest)

Compare three scorers on the labeled event set:
- current deterministic keyword heuristic in `NewsCalendar.mqh`,
- the new LLM prompt scorer,
- a random/majority baseline.

Metrics: directional accuracy and AUC on the 4 h and 24 h labels. **Adopt only if the LLM clearly
beats the heuristic**; otherwise keep the deterministic layer and drop this candidate. This is
research on event-level labels — it is **not** an equity curve and cannot replace a tester run.

### Integration and limits

- Reuses the bridge in `PLAN-2026-11-20-03` and the HTTP forwarder in `PLAN-2026-11-20-04`.
- Python returns a **score only**; the EA keeps all execution, lot/SL/TP, blackout and daily limits.
- No Strategy Tester support for the LLM. **Demo forward test only. No live deployment.**
- Stays unpromoted. The frozen baseline `52cb3372828cca11` is untouched.

### Order of work

1. `PLAN-2026-11-20-01` (Phase D validation) — parked, resume tonight.
2. `PLAN-2026-11-20-02` (MinStop) — prerequisite for the bridge EA.
3. `PLAN-2026-11-20-03` / `-04` (bridge + VPS forwarder).
4. This plan: prompt scorer + labeled evaluation on the VPS.
5. Future: RAM upgrade for a larger model; statement-text feed; LoRA fine-tuning on a separate GPU
   machine; TLS/VPN and sockets.

---

## `PLAN-2026-11-20-06` — Phase E-L2: LoRA fine-tuning experiment (Colab T4 primary)

**Status:** `CODE BUILT` (preparation only). Research candidate, **not adopted**.

**User decision:** the earlier "no fine-tuning in v1" constraint is relaxed
**for this experiment only**. The v1 prompt scorer from PLAN-05 remains the
production path and is unchanged.

### Why

The full 448-event evaluation showed the v1 prompt scorer did **not** beat the
deterministic heuristic (4h AUC 0.4915 / 24h AUC 0.4359 vs 0.4999 / 0.5210).
A controlled LoRA experiment tests whether supervised adaptation can extract
signal that prompting could not. There is no guarantee any signal exists:
both scorers and labels are near-random.

### Hardware / topology

- Training: **free Colab T4** is now the primary path (local bandwidth is only
  ~150–230 KB/s, so the 2.6 GB CUDA wheel was aborted at 9.3%). The local RTX
  5050 8 GB / 31.3 GB PC remains an alternative if internet improves.
  QLoRA: 4-bit NF4 base + fp16 (T4) / bf16 (local) LoRA r16, batch 1 ×
  grad-accum 8, max len 1536.
- VPS: **inference only**, 2 GB CPU, unchanged Q4 model. No training on the VPS.
- Separate ML venv (`.venv-lora`); the runtime `venv/` stays stdlib-only.

### Implementation (done)

- `brain/lora/build_dataset.py` → 313 train / 135 eval JSONL, strict temporal
  split, `actual` blanked by default (prevents post-release information leak),
  score target derived from the 24h forward return, Qwen chat format identical
  to the v1 inference prompt.
- `brain/lora/train_lora.py` → QLoRA trainer with `--dry-run` that needs no torch,
  resumable step checkpoints (`--save-steps` / `--keep-checkpoints` / `--resume`).
- `brain/lora/colab_train.py` → standalone Colab trainer: checkpoints every 20
  steps, stable `adapter.zip` + `checkpoint_status.json` mirror, optional Google
  Drive persistence (`LORA_DRIVE`), auto-resume after a runtime recycle.
- `brain/lora/LoRA_ColabTrain.ipynb` → 9-cell runbook with background training,
  progress polling, partial adapter download and final downloads.
- `brain/lora/evaluate_lora.py` → held-out LoRA vs heuristic AUC/accuracy/coverage.
- `brain/lora/export_ollama.py` → merge + Modelfile (dev only).
- `brain/lora/selftest.py` → all offline checks PASS (incl. checkpoint ordering,
  publish and Drive restore); dataset generated.

### Gate (must all pass before any adoption)

1. Separate `.venv-lora` with CUDA torch; confirm `torch.cuda.is_available()`.
2. Train; evaluate on the **untouched** 135-event temporal holdout.
3. LoRA must clearly beat the heuristic on **both** 4h and 24h AUC.
4. Walk-forward + OOS comparison, then demo forward test.
5. Only then a separate deployment decision. **No live deployment.**

No EA, MQL5, preset or frozen model `52cb3372828cca11` changes. Python returns
a score only - the EA keeps all execution authority.

---

## `PLAN-2026-11-27-01` - News-only comparison: baseline PatternBot vs AI gateway + real article text

**Status:** `REPORT DELIVERED — GATE 3 FAILED / NOT PROMOTED`. Report-only research.
Final 2026-11-27 run: 135 events, 130 with pre-event articles, 126 scored. On the covered
events PatternBot deterministic AUC **0.4905** / accuracy 0.4854 vs AI AUC **0.4197** /
accuracy 0.5159; AI bearish on 125/126 events. Report: `comparison/NEWS_ONLY_REPORT.md`.
Accuracy alone is misleading because of the one-sided bias — see the verdict in the report.

**User decision:** the AI should analyze **real news-article text** (not just calendar fields)
using **base `Qwen/Qwen2.5-1.5B-Instruct` + prompt/few-shot, no retraining**, and the
deliverable is a **news-only comparison** against the deterministic PatternBot news score.
The AI returns a score only; no orders, thresholds, presets or EA changes.

### Why

The Kaggle LoRA emitted a constant `-1.0` on all 135 holdout events (AUC 0.500/0.500)
and was rejected. A prompt-based analyst reading actual article statements is a separate,
no-retraining hypothesis. It must be compared against the existing deterministic scorer
before it can be considered for anything beyond logging.

### Implementation

- `brain/article_feed.py` - fetches the 93 captured VIFX/fxstreet-id URLs, parses the
  `NewsArticle` JSON-LD `articleBody`, `datePublished` and `headline`, and writes
  `brain/data/news_articles.csv` plus a per-URL fetch manifest. 92/93 URLs kept, 83 full
  JSON-LD bodies, 7 headline-only fallbacks (dropped downstream because no publish time).
- `brain/ai_gateway_news.py` - base Qwen2.5-1.5B-Instruct loaded locally from the HF cache,
  driven through its chat template with `temperature=0`, `<|im_end|>` stop, deterministic
  cache keyed by event + article SHA256 + text budget, and a raw-output audit log.
  An injectable `chat_fn` allows offline selftests without the model.
- `brain/prompts/article_v1.txt` - few-shot prompt; explicit score convention
  (positive = gold UP) with concrete numeric examples. `<n>` placeholders were removed
  after a diagnostic showed the model treating them literally.
- `comparison/compare_news_only.py` - links only articles published **strictly before**
  the event time (72h window, newest 2), scores both sides on the same 135 high-impact
  USD events from `brain/lora/data/eval.jsonl`, writes all predictions + metrics.
- `comparison/write_news_only_report.py`, `comparison/NEWS_ONLY_README.md` - full
  side-by-side report and reproduction steps.

### Gate (must all pass before any adoption)

1. Real article bodies with trustworthy publish times (no look-ahead). DONE: 85 usable.
2. Event coverage: 130/135 events have at least one pre-event article. DONE.
3. AI score must clearly beat the deterministic news scorer on AUC **and** accuracy on the
   covered events. **FAILED** — AI AUC 0.4197 < baseline 0.4905; accuracy 0.5159 is a bias
   artifact (125 bearish / 1 neutral / 0 bullish). No promotion.
4. Walk-forward + clean OOS comparison, then demo forward test. PENDING.
5. Only then a separate deployment decision. **No live deployment.**

Nothing in this plan changes the frozen model `52cb3372828cca11`, the EA, or any preset.
No AI output may influence an order until steps 3-5 pass.

---

## `PLAN-2026-11-29-01` - Offline fusion replay (deterministic + AI news score)

**Status:** `DONE / FUSION REJECTED IN PROXY REPLAY`. Event-level research only, not promoted.

Built `comparison/compare_fusion.py` and generated `fusion_predictions.csv`,
`fusion_summary.json` and `FUSION_REPORT.md` from the existing 135-event corpus.
The corpus has no per-event chart probabilities, so the deterministic news score was used
as a **proxy** for the technical side. This tests only whether adding the AI article score
improves the deterministic score — it does not validate the live Phase E bridge.

Result on the 126 covered events (24h labels):

| Signal | AUC | Accuracy |
|---|---:|---:|
| Deterministic baseline | 0.4905 | 0.4854 |
| AI article score | 0.4197 | 0.5159 |
| Fused normal 1.5:1 | 0.4664 | 0.5042 |
| Fused high 2:1 | 0.4711 | 0.5172 |

AUC did not improve over baseline in either profile; accuracy improved but is not
sufficient for adoption. Fusion stays report-only. A real chart-score replay would require
per-event frozen-model probabilities, followed by walk-forward + OOS and demo forward test.
No EA, preset or threshold was changed; `52cb3372828cca11` unchanged.

---

## `PLAN-2026-11-29-02` - Fusion replay with REAL frozen-model chart score

**Status:** `DONE / AI LAYER REJECTED`. Event-level research only, not promoted.

Added `research/mqh_model.py`, which parses the static arrays in
`PatternModel.mqh` back into Python and **enforces hash `52cb3372828cca11`**.
`comparison/compare_fusion_chart.py` computes P(up) on the last closed M30/H1/D1 bar
strictly before each event, builds `tech_score` with the same function used by the
bridge, and fuses it with the AI article score under 1.5:1 and 2:1 profiles.

Results on 126 events (24h labels, 0 chart errors):

| Signal | AUC | Accuracy |
|---|---:|---:|
| Deterministic news score | 0.4905 | 0.4854 |
| AI article score | 0.4197 | 0.5159 |
| **Frozen-model chart score** | **0.5199** | 0.5143 |
| Fused chart+AI normal 1.5:1 | 0.4492 | 0.5200 |
| Fused chart+AI high 2:1 | 0.4598 | 0.5200 |

Chart-vs-AI directional agreement was 0.9841; both were bearish on almost every event.
Adding the AI score made the signal more one-sided (125 bearish / 1 neutral) and
**reduced AUC from 0.5199 to ~0.45**. The AI layer adds no value and is NOT PROMOTED.
Outputs: `fusion_chart_predictions.csv`, `fusion_chart_summary.json`,
`FUSION_CHART_REPORT.md`. No EA, preset, threshold or model was changed.

---

## `PLAN-2026-11-29-03` - Guard-OFF regression drift diagnosed; legacy-risk preset created

**Status:** `PASS (2026-11-30 05:58)`. Not promotion, not a model change.

The 2026-11-29 11:47 guard-OFF/news-OFF run had a fully valid banner (SNIPE, no OVERRIDE,
hash `52cb3372828cca11`, Core ON / Scalp OFF, Guard OFF, News OFF, 2026-08-01 → 11-18,
$1,000, every tick, 16,117,454 ticks / 3,506 bars) but returned **2,040.22 USD**, not the
validated **1,831.42 USD**. Votes (9,617), no-trades (3,406) and decisions (100 all SELL)
were byte-identical to the validated run; the difference was 20 `daily_loss_halt` SKIPs,
50/11 pending set/failed instead of 60/16, and 13 trades instead of 15.

Cause: `PatternBot_Snipe_GuardOFF_Regression.set` explicitly enabled the Phase B "always
active" risk caps `MaxTotalLots=0.5` and `MaxDailyLossPct=5.0`. Those inputs were added in
the v2.00 Phase B rewrite **after** the validated 07:33 run, so the baseline was effectively
unlimited lots with no daily-loss halt. The 5% kill switch removed entries on six days in
September, including two losing trades.

Actions: created `PatternBot_Snipe_LegacyRisk_Regression.set` (99 explicit inputs,
`MaxTotalLots=0`, `MaxDailyLossPct=0`, `LogFileName=PatternBot_LegacyRegression.csv`) and
neutralized the auto-saved `PatternBot.set` to the same two values. No EA recompile needed.

Next: Load the new preset, deposit $1,000, Every tick, 2026-08-01 → 11-18, verify the banner
also reads `Guards : total lots<= 0.00 daily loss<= 0.00%`, and confirm 1,831.42 USD /
100 SELL / 15 trades / 60 pending set / 16 failed. Only then proceed to guard-ON and demo
forward tests. Frozen model `52cb3372828cca11` unchanged.

**Re-run 2026-11-30 05:58 — PASS:** with the new preset loaded, the banner read
`Guards : total lots<= 0.00 daily loss<= 0.00%` and the tester returned **1,831.42 USD**,
100 SELL decisions, 15 trades (6 TP / 9 SL), 60 pending set / 16 failed, zero SKIPs —
byte-identical to the validated 07:33 baseline on all decision/pending/trade metrics.
The current EA build is regression-clean; the phase B/C/D + E-0 code paths do not alter
the validated baseline when all opt-in layers are off. Next: `AIMode=0` log-only demo
check, then guard-ON backtests, then demo forward test. No live deployment.

---

## `PLAN-2026-11-30-01` - Offline AIMode=0 bridge fusion round-trip

**Status:** `OFFLINE PASS (2026-11-30 06:15)`. Plumbing check only, not promotion.

Ran `.\\venv\\Scripts\\python.exe -m comparison.run_bridge_fusion_check`. The script creates
a realistic `phase_e_snapshot_v1` from the frozen PatternBot model on closed bars, invokes
the real `brain.bridge.decision_service --fusion`, validates the v2 decision with the same
rules as `PhaseEBridge.mq5`, and prints the EA log rows that `AIMode=0` would produce.

Key result: the first event was rejected by `MinConfidence=0.50` (confidence 0.4863) as
expected; a scan showed 50 of 126 covered events clear 0.50. The checker then selected the
first passing real event (`Initial Jobless Claims`, impact 2) and got:

```
AI_DECISION_OK,SELL,0.5126,-0.1126,base-qwen2.5-1.5b-article-v1+frozen-patternbot
AI_FUSION,SELL,-0.0689,-0.2000,-0.1126
AI_LOG_ONLY,SELL,AIMode=0  (no AI_PENDING_SET expected)
```

Frozen model hash `52cb3372828cca11` was enforced; tech score -0.068903, AI news score
-0.2000, combined -0.112602 with 2:1 high-impact weights. No order was sent and no real
`PhaseEBridge.csv` was created. Report: `comparison/BRIDGE_FUSION_CHECK.md`.

This confirms the `AI_FUSION` path is wired correctly offline. It does **not** validate the
AI/news layer. The live log-only step remains: attach `PhaseEBridge` to demo XAUUSD M30,
`AIMode=0`, `LiveTrading=false`, `InpMagic=123459`, `InpFillingMode=1`,
`MinStopDistancePoints=0`; confirm `AI_DECISION_OK` -> `AI_FUSION` -> `AI_LOG_ONLY` and no
`AI_PENDING_SET` in the real `MQL5\\Files\\PhaseEBridge.csv`. No live deployment. AI/news
remains NOT PROMOTED on all research gates.

---

## `PLAN-2026-12-04-02` - Demo-forward preset for the validated baseline

**Status:** `READY (DEMO ONLY)`. Not promotion, not a model change.

Created `MQL5/Profiles/Tester/PatternBot_DemoForward_Baseline.set`: 99 explicit inputs copied
from the PASSED legacy-risk regression, except its own log file
`PatternBot_DemoForward.csv`. Settings: SNIPE / `UsePreset=true` / no OVERRIDE /
`LiveTrading=true` / lot 0.1 / FOK / `MinStopDistancePoints=0` / `MaxTotalLots=0` /
`MaxDailyLossPct=0` / guard OFF / news OFF / core ON / scalp OFF / hash `52cb3372828cca11`.
Clean LF; no CRCRLF. The auto-saved `PatternBot.set` was neutralized to the same config.

Operator steps: demo account only, XAUUSD M30, attach `PatternBot.ex5`, **Load** the preset,
verify the banner (`Mode : SNIPE`, no OVERRIDE, `Guards : 0.00 / 0.00%`, `BaselineGuard: OFF`,
`News : OFF`, `Core : ON / Scalp : OFF`, `Min stop : 0 points (LEGACY)`), then enable Algo
Trading and monitor `MQL5\\Files\\PatternBot_DemoForward.csv`. Expect ~100% SELL decisions.
No live/cash account. `MaxTotalLots=0` / `MaxDailyLossPct=0` match research but remove those
brakes, so this preset must never be used on a funded account. No EA/model/preset promotion
beyond demo-forward validation of the frozen baseline.

---

## `PLAN-2026-12-19-01` - Phase F (candidate): Fibonacci retracement + harmonic (XABCD/PRZ) pattern layer

**Status:** `PROPOSED` (2026-12-19). Plan only — **not implemented, not validated, not promoted**.

**Source:** `HARMONIC_PATTERN.md` (project root). The doc is a machine-checkable rulebook for
Fibonacci retracement and harmonic pattern detection; it explicitly warns there is no proven
standalone edge and requires confluence, risk management, walk-forward/OOS, and demo-first.

**Intent.** Add a *separate* scan/calibration layer that detects Fibonacci retracement zones and
harmonic XABCD patterns as zone-finding/confluence signals. This is **not** a change to the frozen
PatternBot baseline (`52cb3372828cca11`) and **not** a promotion of the unvalidated SWING work.

### Hard constraints (non-negotiable)

- Do **not** modify `PatternModel.mqh` / model hash `52cb3372828cca11`, feature order, parity,
  or the validated SNIPE baseline presets.
- No live deployment. No Strategy Tester "edge" claim without costs/spread/slippage.
- Scan-only / log-only first. No order placement until calibration gates pass.
- Use only **confirmed** swings (no lookahead/repainting). Drop/ignore the forming bar.
- Gold/XAUUSD uses ATR-based buffers (no fixed-pip assumption).
- Reuse existing safety filters where applicable: spread cap, Phase D news blackout guard,
  Phase C risk discipline, demo-forward only.

### Scope (candidate design)

1. **Swing detector (shared primitive)**
   - Fractal/pivot swings with configurable strength `n` (2-5) and/or ZigZag/ATR confirmation
     (`k * ATR(14)`, k configurable). Confirmed only after right-side bars exist.
   - Output alternating swing points with price, bar index/time, direction.

2. **Fibonacci retracement module**
   - Compute retracement levels `0.236/0.382/0.500/0.618/0.786` and extensions
     `1.0/1.272/1.618/2.0/2.618` from the last confirmed swing.
   - "Golden zone" = `0.500-0.618` (configurable). Record zone touch + trigger candidates
     (engulf/pin bar, RSI divergence, LTF structure break) as scan events, not orders.
   - Invalidation: close beyond `0.786/1.0` or age-out.

3. **Harmonic pattern module (XABCD)**
   - Patterns/rules per doc: Gartley, Bat, Alt Bat, Butterfly, Crab, Deep Crab, Cypher, ABCD.
   - Ratios checked with tolerance (default +/-0.03 absolute / +/-3-5% band, configurable).
   - Geometry validation (alternating swings, point ordering, B/C constraints). Cypher uses its
     own C-vs-XA / D-vs-XC measurement.
   - Reject `XA < 2 * ATR`. Optional time-symmetry and score threshold (>=0.90 suggested).
   - PRZ = [min(projections), max(projections)] from XA/BC/AB=CD projections; flag wide PRZ
     (> ~1.5 * ATR) as low quality.

4. **Confluence scorer (reporting, not execution authority)**
   - Additive score from doc: valid harmonic (+2), narrow PRZ (+1), PRZ overlaps larger-swing
     0.5/0.618 (+2), S/R/prior-swing overlap (+1), HTF trend agreement (+1), trigger (+2),
     no high-impact news in window (+1 or hard block).
   - Log component breakdown per candidate so calibration can measure which components carry value.

5. **Forward/scan evaluation (no EA orders)**
   - New calibrator script (candidate name: `HarmonicScan.mq5`) writing a CSV report.
   - For each completed setup record: pattern/fib type, ratios, score, PRZ width, spread/news state,
     and forward outcome (MFE/MAE, hit +1R before -1R / TP1-TP3 / invalidation, within horizon).
   - Report Wilson 95% CI and mark `LOW_SAMPLE`; require hundreds of samples across regimes
     (doc pitfall #4) before any trade-mode consideration.

6. **Integration boundary**
   - Implement as a new include (candidate: `MQL5/Include/HarmonicPatterns.mqh`) + scan script.
     Do **not** wire into `PatternBot.mq5` decision/execution path during this plan.
   - If later promoted to an EA mode, it must be a separate opt-in mode with its own magic/preset,
     scan-only default, and full gate — mirroring the SWING rollout discipline.

### Files (planned, none created by this plan)

- `MQL5/Include/HarmonicPatterns.mqh` (new) - swing/ratio/PRZ/scoring engine.
- `MQL5/Scripts/HarmonicScan.mq5` (new) - historical calibrator, no trades.
- `MQL5/Profiles/Tester/PatternBot_Harmonic_Scan.set` (new, only if/when an EA mode exists).
- `comparison/` or report CSV under `MQL5/Files/` for scan output.

### Acceptance gate (before any order-capable mode)

1. Code compiles 0 errors / 0 warnings; no change to frozen baseline hash/parity.
2. No-lookahead unit/smoke checks pass (confirmed-swing only; forming bar excluded).
3. Scan report produced on XAUUSD M30/H1 with costs/spread assumptions; hundreds of samples or
   explicitly marked insufficient.
4. Component-level metrics show which confluence terms have expectancy; no single-component
   "looks good on 20 trades" promotion.
5. Walk-forward + clean OOS (Every tick, explicit dates) reviewed; then demo forward test only.
6. Keep AI/news/SWING promotion rules: this layer remains unpromoted until it passes the same
   evidence bar. No live deployment.

### Notes / risks

- Overlaps conceptually with unvalidated SWING (both are structure/zone tools). Do not stack two
  unvalidated entry layers; calibrate independently and compare.
- Harmonic patterns are rare; sample size will be small per symbol/timeframe - expect LOW_SAMPLE.
- Pattern ambiguity (same swings fit multiple patterns) must resolve by priority or highest score;
  log the ambiguity.
- The doc's own bottom line applies: **no proven standalone edge**. Treat as a confluence input,
  not a standalone signal.
