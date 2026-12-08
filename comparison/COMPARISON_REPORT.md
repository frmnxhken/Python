# PatternBot vs Kaggle-trained AI model - full prediction and result comparison

Generated 2026-11-27 from the **same 135-event untouched temporal holdout** used by the
Kaggle run. Every prediction is shown below. Event-level research only: the AI path has
**no Strategy Tester equity curve** (the tester has no network/LLM), so it is demo-forward-only.

## 0. What was actually tested

| Side | Scorer | Where it runs | Equity curve? |
|---|---|---|---|
| **A - PatternBot (no AI model)** | frozen GBM `52cb3372828cca11` for votes + deterministic news heuristic (port of `NewsCalendar.mqh`) | inside `PatternBot.mq5` | **Yes** - validated backtest |
| **B - AI bridge + trained model** | Kaggle QLoRA `Qwen/Qwen2.5-1.5B-Instruct`, step 120, via `PhaseEBridge.mq5` + `brain/bridge/` | external service, score only | **No** - demo forward only |

Both event-level scorers are pushed through the EA's own decision rule:

```
f = 0.5 + 0.5 * 0.8 * score      # NewsStrength = 0.8
BUY if f > 0.55 ; SELL if f < 0.45 ; otherwise abstain
```

---

## 1. Side A - PatternBot (no AI model) - result

Validated EA backtests already on record (deterministic path, frozen model, no news/AI):

| Window | Deposit | Final balance | Return | Decisions | Trades |
|---|---:|---:|---:|---:|---:|
| In-sample 2026-01-01 -> 08-01 | $1,000 | **$4,189.76** | +318.98% | 447 (446 SELL / 1 BUY) | 65 |
| Out-of-sample 2026-08-01 -> 11-18 | $1,000 | **$1,831.42** | +83.14% | 100 (all SELL) | 15 |

On the 135-event holdout, PatternBot's deterministic scorer produced:

- 4h: **57.66% accuracy**, **AUC 0.5751**, 111 signals (57 BUY / 54 SELL), coverage 82.22%.
- 24h: **50.45% accuracy**, **AUC 0.5063**, same 111 signals, sum of signed forward return -2.90%.

---

## 2. Side B - AI bridge + Kaggle-trained model - result

The bridge was built and connected in this session:

| Component | File | Status |
|---|---|---|
| Thin EA (writes snapshot, validates decision, executes limits) | `MQL5/Experts/PhaseEBridge.mq5` / `.ex5` | **compile PASS - 0 errors / 0 warnings** |
| Decision service (EA snapshot -> score-only decision) | `brain/bridge/decision_service.py` | **selftest PASS** |
| Local/VPS forwarder (file <-> HTTP, fail-closed) | `brain/bridge/forwarder.py` | **round-trip PASS** |
| Model outputs consumed | `results/lora_self/predictions.json` (adapter SHA256 `3B88BE93...6DC42E`) | 135/135 decisions match |

Result on the same holdout:

- **All 135 AI scores are `-1.0`** - the adapter collapsed to a constant. 135 bridge decisions were emitted, all `SELL`, confidence 1.0.
- 4h: 50.37% accuracy, **AUC 0.5**.
- 24h: 52.59% accuracy, **AUC 0.5**.
- Directional agreement with PatternBot: **54/135** (40.0%); 81 conflicts.

Independent re-evaluation on this machine (loading the extracted adapter itself, not just
the Kaggle JSON) reproduced it exactly: 135 events, 0 parse errors, LoRA mean score
`up = -1.0` and `down = -1.0`, AUC 0.5 / 0.5; heuristic 0.5751 / 0.5063.
See `brain/lora/self/kaggle/eval_report_ours.json`.

> **Important:** the AI's positive `sum_signed_ret` (+12.38% at 24h) is NOT skill. It is an always-SELL bias meeting a holdout in which gold fell more often than it rose. AUC 0.500 means the score carries **zero** ranking information; a constant score would produce the same result. Accuracy 0.5259 is just the majority-class (down) rate.

---

## 3. Head-to-head metrics

| Metric (135 events) | PatternBot heuristic | Kaggle LoRA via bridge | Winner |
|---|---:|---:|---|
| 4h AUC | **0.5751** | 0.5 | PatternBot |
| 4h accuracy (on signals) | **57.66%** (111 signals) | 50.37% (135 signals) | PatternBot |
| 4h BUY / SELL signals | 57 / 54 | 0 / 135 | - |
| 4h coverage | 82.22% | **100.00%** | AI (but constant) |
| 24h AUC | **0.5063** | 0.5 | PatternBot |
| 24h accuracy (on signals) | **50.45%** (111 signals) | 52.59% (135 signals) | PatternBot |
| 24h BUY / SELL signals | 57 / 54 | 0 / 135 | - |
| 24h coverage | 82.22% | **100.00%** | AI (but constant) |

---

## 4. All 135 predictions, side by side

`PB` = PatternBot heuristic, `AI` = Kaggle LoRA through the bridge.
`4h↑`/`24h↑` = 1 when gold rose over that horizon. `OK` = correct, `X` = wrong, `-` = abstain.

| # | Event (UTC) | Title | 4h↑ | PB score | PB | PB 4h | AI score | AI | AI 4h | Same | 24h↑ | PB 24h | AI 24h |
|---:|---|---|---:|---:|---|---|---:|---|---|---|---|---|
| 1 | 2026-08-11 16:00 | Existing Home Sales | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 2 | 2026-08-12 14:30 | CPI m/m | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 0 | OK | OK |
| 3 | 2026-08-12 14:30 | Core CPI m/m | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 0 | OK | OK |
| 4 | 2026-08-12 14:30 | CPI y/y | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 5 | 2026-08-12 14:30 | Core CPI n.s.a. m/m | 1 | +0.00 | NONE | - | -1.00 | SELL | X | N | 0 | - | OK |
| 6 | 2026-08-12 14:30 | CPI | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 7 | 2026-08-12 16:30 | EIA Crude Oil Stocks Change | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 8 | 2026-08-12 19:00 | 10-Year Note Auction | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 9 | 2026-08-13 14:30 | PPI m/m | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 10 | 2026-08-13 14:30 | Initial Jobless Claims | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 11 | 2026-08-13 19:00 | 30-Year Bond Auction | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 12 | 2026-08-14 14:30 | Retail Sales m/m | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 13 | 2026-08-14 14:30 | Core Retail Sales m/m | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 14 | 2026-08-19 16:30 | EIA Crude Oil Stocks Change | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 15 | 2026-08-20 14:30 | Philadelphia Fed Manufacturing Index | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 16 | 2026-08-20 14:30 | Initial Jobless Claims | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 17 | 2026-08-25 16:00 | New Home Sales | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 18 | 2026-08-25 16:00 | CB Consumer Confidence Index | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 19 | 2026-08-26 14:30 | Durable Goods Orders m/m | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 20 | 2026-08-26 14:30 | Core PCE Price Index m/m | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 21 | 2026-08-26 14:30 | Core PCE Price Index y/y | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 22 | 2026-08-26 14:30 | GDP q/q | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 23 | 2026-08-26 14:30 | GDP Sales q/q | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 24 | 2026-08-26 16:30 | EIA Crude Oil Stocks Change | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 25 | 2026-08-27 14:30 | Initial Jobless Claims | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 26 | 2026-08-31 15:45 | MNI Chicago Business Barometer | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 27 | 2026-09-01 15:45 | S&P Global Manufacturing PMI | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 28 | 2026-09-01 16:00 | ISM Manufacturing PMI | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 29 | 2026-09-01 16:00 | ISM Manufacturing Prices Paid | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 30 | 2026-09-01 16:00 | JOLTS Job Openings | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 31 | 2026-09-02 14:15 | ADP Nonfarm Employment Change | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 32 | 2026-09-02 16:30 | EIA Crude Oil Stocks Change | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 33 | 2026-09-03 14:30 | Initial Jobless Claims | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 34 | 2026-09-03 15:45 | S&P Global Services PMI | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 35 | 2026-09-03 16:00 | ISM Non-Manufacturing PMI | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 36 | 2026-09-03 16:00 | ISM Non-Manufacturing Prices Paid | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 37 | 2026-09-04 14:30 | Unemployment Rate | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 38 | 2026-09-04 14:30 | Nonfarm Payrolls | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 39 | 2026-09-04 14:30 | Average Hourly Earnings m/m | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 40 | 2026-09-09 19:00 | 10-Year Note Auction | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 41 | 2026-09-10 14:30 | PPI m/m | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 42 | 2026-09-10 14:30 | Initial Jobless Claims | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 43 | 2026-09-10 16:00 | Existing Home Sales | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 44 | 2026-09-10 18:00 | EIA Crude Oil Stocks Change | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 45 | 2026-09-10 19:00 | 30-Year Bond Auction | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 46 | 2026-09-11 14:30 | CPI m/m | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 47 | 2026-09-11 14:30 | Core CPI m/m | 1 | +0.00 | NONE | - | -1.00 | SELL | X | N | 0 | - | OK |
| 48 | 2026-09-11 14:30 | CPI y/y | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 49 | 2026-09-11 14:30 | Core CPI n.s.a. m/m | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 50 | 2026-09-11 14:30 | CPI | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 51 | 2026-09-16 14:30 | Retail Sales m/m | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 52 | 2026-09-16 14:30 | Core Retail Sales m/m | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 53 | 2026-09-16 16:30 | EIA Crude Oil Stocks Change | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 54 | 2026-09-16 20:00 | Fed Interest Rate Decision | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 55 | 2026-09-16 20:30 | FOMC Press Conference | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 56 | 2026-09-17 14:30 | Philadelphia Fed Manufacturing Index | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 57 | 2026-09-17 14:30 | Initial Jobless Claims | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 58 | 2026-09-23 16:30 | EIA Crude Oil Stocks Change | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 0 | OK | OK |
| 59 | 2026-09-24 14:30 | Initial Jobless Claims | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 60 | 2026-09-24 16:00 | New Home Sales | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 61 | 2026-09-25 14:30 | Durable Goods Orders m/m | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 62 | 2026-09-29 16:00 | CB Consumer Confidence Index | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 1 | - | X |
| 63 | 2026-09-29 16:00 | JOLTS Job Openings | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 64 | 2026-09-30 14:15 | ADP Nonfarm Employment Change | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 65 | 2026-09-30 14:30 | Core PCE Price Index m/m | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 66 | 2026-09-30 14:30 | Core PCE Price Index y/y | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 67 | 2026-09-30 14:30 | GDP q/q | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 68 | 2026-09-30 14:30 | GDP Sales q/q | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 69 | 2026-09-30 15:45 | MNI Chicago Business Barometer | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 70 | 2026-09-30 16:30 | EIA Crude Oil Stocks Change | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 71 | 2026-10-01 14:30 | Initial Jobless Claims | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 72 | 2026-10-01 15:45 | S&P Global Manufacturing PMI | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 73 | 2026-10-01 16:00 | ISM Manufacturing PMI | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 74 | 2026-10-01 16:00 | ISM Manufacturing Prices Paid | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 75 | 2026-10-02 14:30 | Unemployment Rate | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 76 | 2026-10-02 14:30 | Nonfarm Payrolls | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 77 | 2026-10-02 14:30 | Average Hourly Earnings m/m | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 78 | 2026-10-05 15:45 | S&P Global Services PMI | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 79 | 2026-10-05 16:00 | ISM Non-Manufacturing PMI | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 80 | 2026-10-05 16:00 | ISM Non-Manufacturing Prices Paid | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 81 | 2026-10-07 16:30 | EIA Crude Oil Stocks Change | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 82 | 2026-10-07 19:00 | 10-Year Note Auction | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 83 | 2026-10-08 14:30 | Initial Jobless Claims | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 84 | 2026-10-08 19:00 | 30-Year Bond Auction | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 85 | 2026-10-13 16:00 | Existing Home Sales | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 86 | 2026-10-14 14:30 | CPI m/m | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 87 | 2026-10-14 14:30 | Core CPI m/m | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 88 | 2026-10-14 14:30 | CPI y/y | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 89 | 2026-10-14 14:30 | Core CPI n.s.a. m/m | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 90 | 2026-10-14 14:30 | CPI | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 91 | 2026-10-15 14:30 | Retail Sales m/m | 1 | +0.00 | NONE | - | -1.00 | SELL | X | N | 1 | - | X |
| 92 | 2026-10-15 14:30 | Core Retail Sales m/m | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 93 | 2026-10-15 14:30 | PPI m/m | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 94 | 2026-10-15 14:30 | Philadelphia Fed Manufacturing Index | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 95 | 2026-10-15 14:30 | Initial Jobless Claims | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 96 | 2026-10-15 18:00 | EIA Crude Oil Stocks Change | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 97 | 2026-10-21 16:30 | EIA Crude Oil Stocks Change | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 0 | OK | OK |
| 98 | 2026-10-22 14:30 | Initial Jobless Claims | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 99 | 2026-10-27 14:30 | Durable Goods Orders m/m | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 100 | 2026-10-27 16:00 | New Home Sales | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 101 | 2026-10-27 16:00 | CB Consumer Confidence Index | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 102 | 2026-10-28 16:30 | EIA Crude Oil Stocks Change | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 103 | 2026-10-28 20:00 | Fed Interest Rate Decision | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 104 | 2026-10-28 20:30 | FOMC Press Conference | 1 | +0.00 | NONE | - | -1.00 | SELL | X | N | 0 | - | OK |
| 105 | 2026-10-29 14:30 | Core PCE Price Index m/m | 1 | +0.00 | NONE | - | -1.00 | SELL | X | N | 0 | - | OK |
| 106 | 2026-10-29 14:30 | Core PCE Price Index y/y | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 0 | OK | OK |
| 107 | 2026-10-29 14:30 | GDP q/q | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 108 | 2026-10-29 14:30 | GDP Sales q/q | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 109 | 2026-10-29 14:30 | Initial Jobless Claims | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 110 | 2026-10-30 15:45 | MNI Chicago Business Barometer | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 1 | X | X |
| 111 | 2026-11-02 17:00 | ISM Manufacturing PMI | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 112 | 2026-11-02 17:00 | ISM Manufacturing Prices Paid | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 113 | 2026-11-03 17:00 | JOLTS Job Openings | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 1 | OK | X |
| 114 | 2026-11-04 15:15 | ADP Nonfarm Employment Change | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 115 | 2026-11-04 16:45 | S&P Global Services PMI | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 116 | 2026-11-04 17:00 | ISM Non-Manufacturing PMI | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 117 | 2026-11-04 17:00 | ISM Non-Manufacturing Prices Paid | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 118 | 2026-11-04 17:30 | EIA Crude Oil Stocks Change | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 119 | 2026-11-05 15:30 | Initial Jobless Claims | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 120 | 2026-11-06 15:30 | Unemployment Rate | 1 | +0.00 | NONE | - | -1.00 | SELL | X | N | 1 | - | X |
| 121 | 2026-11-06 15:30 | Nonfarm Payrolls | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 122 | 2026-11-06 15:30 | Average Hourly Earnings m/m | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 123 | 2026-11-10 15:30 | CPI m/m | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 124 | 2026-11-10 15:30 | Core CPI m/m | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 125 | 2026-11-10 15:30 | CPI y/y | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 126 | 2026-11-10 15:30 | Core CPI n.s.a. m/m | 0 | +0.50 | BUY | X | -1.00 | SELL | OK | N | 0 | X | OK |
| 127 | 2026-11-10 15:30 | CPI | 0 | -0.50 | SELL | OK | -1.00 | SELL | OK | Y | 0 | OK | OK |
| 128 | 2026-11-10 20:00 | 10-Year Note Auction | 1 | +0.00 | NONE | - | -1.00 | SELL | X | N | 0 | - | OK |
| 129 | 2026-11-12 15:30 | Initial Jobless Claims | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 1 | - | X |
| 130 | 2026-11-12 17:00 | Existing Home Sales | 1 | -0.50 | SELL | X | -1.00 | SELL | X | Y | 1 | X | X |
| 131 | 2026-11-12 19:00 | EIA Crude Oil Stocks Change | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 1 | OK | X |
| 132 | 2026-11-12 20:00 | 30-Year Bond Auction | 0 | +0.00 | NONE | - | -1.00 | SELL | OK | N | 0 | - | OK |
| 133 | 2026-11-13 15:30 | PPI m/m | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 134 | 2026-11-17 15:30 | Retail Sales m/m | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |
| 135 | 2026-11-17 15:30 | Core Retail Sales m/m | 1 | +0.50 | BUY | OK | -1.00 | SELL | X | N | 0 | X | OK |

The machine-readable version with all fields (forecast/prev/actual, entry price,
forward returns, blended `f`, signed returns) is `comparison/all_predictions.csv`.

---

## 5. Verdict

1. **The trained Kaggle model is not usable.** It emits a single constant `-1.0` for all 135 events; AUC is exactly 0.500 on both horizons. It cannot rank outcomes and cannot be promoted.
2. **PatternBot's deterministic scorer wins** on ranking (AUC 0.5751 vs 0.5000 at 4h) and on accuracy (57.66% vs 50.37%).
3. **The bridge works** - the EA contract, decision service, forwarder and fail-closed behaviour are implemented and compile/round-trip clean - but it is connected to a model with no signal.
4. **No live deployment.** The AI path remains demo-forward-only, and the validated PatternBot preset is unchanged.

### Reproduce

```
.\venv\Scripts\python.exe -m brain.bridge.decision_service --selftest
.\venv\Scripts\python.exe -m brain.bridge.decision_service --events
.\venv\Scripts\python.exe -m comparison.compare_baseline_vs_ai
.\venv\Scripts\python.exe -m comparison.write_report
```
