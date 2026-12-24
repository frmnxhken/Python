# AGENTS.md

## Project Overview

This directory (inside the MetaTrader 5 terminal's `MQL5/Scripts/Python` folder) contains a
**MetaTrader 5 algorithmic trading bot written in Python**. It connects to a running MT5
terminal via the `MetaTrader5` Python package, computes technical indicators locally with
NumPy, and places market orders based on a Bollinger Bands / RSI strategy. All activity is
logged to both a rotating text log and a CSV file.

> ⚠️ This is live-trading software. `ENABLE_TRADING = True` in `main.py` sends **real orders**.
> Change it to `False` for simulation before experimenting.

---

## Current validation state & continuation (as of 2026-11-19) — READ THIS FIRST

> **2026-11-30 update — mandatory regression now PASSES.** The guard-OFF/news-OFF OOS
> regression reproduced **1,831.42 USD** exactly (100 SELL decisions, 15 trades 6 TP / 9 SL,
> 60 pending set / 16 failed, zero SKIPs) using
> `MQL5/Profiles/Tester/PatternBot_Snipe_LegacyRisk_Regression.set` with `MaxTotalLots=0`
> and `MaxDailyLossPct=0`. Source: `20261130.log` / `PatternBot_LegacyRegression.csv`.
> The earlier 2,040.22 drift was caused by the Phase B `MaxDailyLossPct=5.0` daily-loss halt,
> which did not exist in the validated 07:33 build. The current EA build is regression-clean;
> Phase B/C/D and E-0 (`MinStopDistancePoints=0`) do not change the baseline when off.
> Next: `AIMode=0` log-only demo check → guard-ON backtests → demo forward test only.
> **2026-12-04 demo-forward preset ready:** `MQL5/Profiles/Tester/PatternBot_DemoForward_Baseline.set`
> (all 102 inputs explicit, `LiveTrading=true`, `MaxTotalLots=0`, `MaxDailyLossPct=0`,
> `OverrideSLTP=false` (manual exits off),
> guard/news OFF, `LogFileName=PatternBot_DemoForward.csv`); auto-saved `PatternBot.set` was
> neutralized to the same config. Attach to XAUUSD M30 on a **demo** account only, Load the
> preset, verify the banner, then enable Algo Trading. No live/cash account.
> AI/news remains NOT PROMOTED on all research gates.

This is the handoff point. A full model validation cycle concluded with the **baseline as the
winner**; Phase B added candidate layers and Phase C added an opt-in anti-greed guard. **Code is
complete for all three phases — only manual tester / demo forward validation remains.**

**Active / validated configuration (do not change without the full gate):**
- Model: `MQL5/Include/PatternModel.mqh`, hash **`52cb3372828cca11`** (rollback copy
  `PatternModel-old.mqh` holds the same validated baseline). 12 features, 40 trees, 0.55/0.45.
- EA: `MQL5/Experts/PatternBot.mq5` (compiled `.ex5`), `StrategyMode=1` SNIPE, `UsePreset=true`,
  `OverrideThresholds=false`. `InpFillingMode=1` (FOK) required by this broker.
- Presets: `MQL5/Profiles/Tester/PatternBot_Snipe_Low1k.set` (in-sample) and
  `PatternBot_Snipe_Low1k_OOS.set` (clean OOS, explicit `OverrideThresholds=false`).

**Results that established the baseline:**
- In-sample 2026-01-01 → 08-01, $1,000: **4,189.76 USD (+318.98%)**, 447 decisions
  (1 BUY / 446 SELL), 65 trades (1 BUY SL + 64 SELL = 25 TP / 39 SL), +348.99 gross.
- Out-of-sample 2026-08-01 → 11-18, $1,000: **1,831.42 USD (+83.14%)**, 100 decisions
  (all SELL), 15 trades (6 TP / 9 SL), +90.53 gross, 60 pending set / 16 failed.
- Out-of-sample same period, $10,000 (clean preset, 2026-11-19): **10,831.42 USD (+831.42 =
  +8.31%)** — identical absolute profit and trades; lot is fixed 0.1 (`UseRiskPercent=false`),
  so larger balance only lowers the % return, it does not scale position size.
- **The signal is genuinely short-only in both windows** (446/447 and 100/100 SELL). This is a
  strategy characteristic, not a bug — do not try to "fix" it with BUY thresholds.

**Rejected — do not repeat without a new hypothesis:**
- Balanced challenger `c2c5e6be1c25213f`: 0 trades, flat $1,000 (P(up) collapsed to ~0.5, no quorum).
- Threshold A/Bs: 0.49/0.44 → 924.80; 0.50/0.45 → 3,979.56; 0.49/0.45 → 3,873.86 — all below
  baseline. Every added BUY stopped out; SELL side was byte-identical across runs. Threshold
  tuning is exhausted.
- `UsePreset=false` for A/Bs (silently disables SNIPE pending logic) — use `OverrideThresholds`.

**Next step:** a *meaningful* real-ticks forward test — the broker's real-tick history only
begins 2026-11-18, so the 1-day 09:33 run was inconclusive (10 SELL decisions, 6 pending limits
expired, 0 fills, flat $1,000). Accumulate weeks of real ticks on the demo, then re-test, or use
"every tick" modeling over a longer window. $1k and $10k generated-tick backtests both PASS.
**No retrain** unless a deliberate, controlled challenger is requested through the full gate
(Colab → DumpFeatures → parity PASS → recompile both EAs → walk-forward + OOS). Do not
blind-swap `PatternModel.mqh`.

**Phase B (2026-11-19):** the EA supports dual-layer HYBRID trading with two candidate models.
All three parity gates PASS (baseline 480, long 480, scalp 120 provisional). All three real-ticks
backtests are complete: HYBRID 1,453.50 USD (architecture PASS, 2 core-SHORT fills), long-only
flat (0 votes, unvalidated), scalp flat (spread-blocked, inconclusive). No candidate is promoted.
See `PHASEB_QUICKSTART.md`; the frozen baseline above is the only validated model.

**Phase C (2026-11-19):** opt-in **Baseline Guard** (input group 10, `UseBaselineGuard=false` by
default) adds a 2-entry/day cap, high-conviction +2 bonus slots (1 best chance + 1 hedge),
drawdown/loss/give-back kill switches and manual-exit discipline — see the Phase C section below
and `PHASEC_QUICKSTART.md`. Compile PASS; tester regression, guard backtests and demo forward
test are still pending.

**Ready-to-use $10k preset:** `MQL5/Profiles/Tester/PatternBot_Snipe_High10k_Clean.set` — the
validated SNIPE config plus an explicit `OverrideThresholds=false` (hardened against the
stale-input leak). Deposit $10,000 is a Settings-tab value, not stored in the `.set`. Before
trusting any run, confirm the banner reads `Mode : SNIPE`, `Snipe limit : ON`,
`Thresholds : BUY > 0.55  SELL < 0.45` (no `(OVERRIDE)`), hash `52cb3372828cca11`.

**Demo forward-test checklist (short):** demo account, attach PatternBot to XAUUSD M30,
`StrategyMode=1`, `UsePreset=true`, `LiveTrading=true`, lot 0.1, FOK filling; let it run and
log votes/decisions to `PatternBot.csv`. Verify the banner, then monitor decision direction
(expect ~100% SELL) and trade outcomes. Do **not** forward-test on a live account.

**How to continue when the user reports a new run:**
1. Authoritative inputs/results: `...\MetaQuotes\Tester\D0E8209F77C8CF37AD8BF550E51FF075\
   Agent-127.0.0.1-3000\logs\20261119.log` (or the day's log). Verify the banner first:
   `Mode : SNIPE`, `Snipe limit : ON`, `Thresholds : BUY > 0.55  SELL < 0.45` with **no
   `(OVERRIDE)`**, and `Model hash  : 52cb3372828cca11`. For a Phase C run also confirm
   `BaselineGuard: ON` (OFF means a baseline regression, not a guard test) and read the
   `Core` / `Scalp` layer lines — `Core : OFF` + `Scalp : ON` is the scalp-only path, which goes
   flat on this broker because actual spread 50 > the 20-point cap. Decode as UTF-16 if bytes
   start FF/FE.
2. Decisions/votes: `...\Agent-127.0.0.1-3000\MQL5\Files\PatternBot.csv` (last run only — copy it
   before the next run if you need to keep it; the Phase C presets write their own files). The CSV
   has **no header row** — column 0 is the event name. Parse events with a `csv.reader`; check
   `DECISION` direction, `PENDING_SET`/`PENDING_FAILED`, and vote TFs (W1 = 0 is expected). For
   Phase C also check `NEW_DAY`, `HIGH_CONVICTION`, `BEST_CHANCE`, `HEDGE_TRIGGER`, `DEAL_OUT`,
   `MANUAL_EXIT`, `RISK_HALT`, `TARGET_HIT` — absence means the guard was OFF. A `COST_SKIP` line
   reading `max_spread=20, spread=50` means signals were filtered before entry, not a model failure.
3. Derive trades from `deal #N ... done` + `stop loss/take profit triggered #N` lines in the
   agent log; pair order `N` with closing order `N+1` (helper: `Temp\opencode\multi_run_analysis.py`,
   not project code).
4. Append the result to `changelog.md` with a **Change summary table** and update the master
   **Change matrix** at the top in the same edit. Update this section's results accordingly.

**Operational traps (verified this session):**
- After recompiling, the tester caches the old `.ex5` — re-select the Expert (another EA, then
  PatternBot) or restart MT5, or new inputs are silently dropped (VOID 06:52 run).
- MT5 retains inputs absent from a loaded `.set` — `OverrideThresholds=true` can leak; use the
  clean OOS preset and check the banner (VOID 07:31 run used SCALP_M30 by mistake).
- The tester auto-saves current inputs to `MQL5/Profiles/Tester/PatternBot.set` on Start. Hitting
  Start without clicking **Load** reuses those stored inputs (including stale
  `OverrideThresholds=true`) regardless of any `.set` file that exists on disk — see VOID 09:20
  ($10k attempt that silently re-ran the $1,000 OOS). Always **Load** the intended preset and
  set the deposit on the Settings tab (deposit is never stored in a `.set`).
- `terminal.ini [Tester] TicksMode=4` = "Every tick based on real ticks". This broker's real ticks
  start 2026-11-18, so that modeling mode silently clamps the test window to that single day even
  if From/To are typed differently. For the OOS regression set **Modeling = "Every tick"**
  (generated ticks, `TicksMode=0`) **before** setting From 2026-08-01 / To 2026-11-18, deposit
  $1,000. Verify the banner's first timestamp reads `2026.08.01`, not `2026.11.18`.
- W1 casts no votes in the tester (~53 weekly bars < `PF_BARS` 240), so quorum 3 = unanimity of
  M30/H1/D1.

---

## Phase B status (2026-11-19) — code complete, validation pending

Full details are in `PHASEB_QUICKSTART.md`; the implementation is logged in `changelog.md`.

- **Frozen baseline unchanged:** `PatternModel.mqh` = `52cb3372828cca11`.
  `PatternModel-old.mqh` was found missing and restored byte-identical. Never retrain or
  overwrite it.
- **Two new candidate models (NOT promoted):**
  - `PatternModelLong.mqh` = `baa9861555a900ee` — long core; holdout AUC 0.5054, BUY votes at
    0.55 are ~7.7% M30 / 6.0% H1 / 2.9% D1, so quorum-3 long entries are rare.
  - `PatternModelScalp.mqh` = `37decbc533ee0bb3` — M5 scalp; holdout AUC 0.5050, 17 BUY /
    812 SELL / 671 abstain (also short-biased). **PROVISIONAL**: broker real ticks start
    2026-11-18 even though M5 bars reach back to 2026-05-22.
- **Model accuracy scores** (source: `research/models/last_train_report*.json`; holdout AUC is the
  recorded metric — `0.50` means random guessing):

  | Model | Hash | Holdout AUC | Walk-forward AUC | Samples | Votes @0.55/0.45 |
  |---|---|---|---|---|---|
  | Baseline core (SHORT, active) | `52cb3372828cca11` | ~0.502¹ | ~0.50 | 12,967 | 460 BUY / 7,956 SELL / 10,268 abstain |
  | Long core (candidate) | `baa9861555a900ee` | 0.5054 | 0.5156 | 12,345 | 141 BUY @0.55 |
  | Scalp M5 (candidate, provisional) | `37decbc533ee0bb3` | 0.5050 | 0.5059 | 6,000 | 17 BUY / 812 SELL / 671 abstain |

  ¹ The baseline's original training report was overwritten by later runs; this value is from a
  diagnostic on the same refreshed data (changelog 06:05, GBM holdout AUC 0.5022). The compiled
  baseline is hash-verified from `PatternModel.mqh`. All three models are **near-random
  predictors**; plain classification accuracy would be roughly the majority-class rate (~53%
  down) with most bars abstaining. The profitable baseline edge comes from the 0.45 SELL
  threshold, quorum and SNIPE execution — **not** from predictive accuracy. Note:
  `last_train_report.json` / `last_export.json` currently hold a smoke-test model
  `10ed30f291c00fc7` (AUC 0.5024), neither the baseline nor the rejected `c2c5e6be1c25213f`
  challenger — do not attribute those files to the active model.
- **EA:** `PatternBot.mq5` v2.00, 0 errors / 0 warnings. Modes 4 `SCALP_M5`, 5 `SNIPE_BI`,
  6 `HYBRID`; modes 0–3 preserve the validated baseline. `Direction` and `Term` selectors,
  core magic 123456, scalp magic 123457, combined `MaxTotalLots` and daily-loss guards,
  dashboard, effective-settings banner, startup warnings, `Layer` column appended to CSV.
- **Dump scripts:** `DumpFeaturesLong.mq5` and `DumpFeaturesScalp.mq5` compile cleanly and place
  no trades.
- **Presets:** `PhaseB_Hybrid_Baseline.set`, `PhaseB_Scalp_M5_Only.set`,
  `PhaseB_Long_Core_Only.set` in `MQL5/Profiles/Tester/`. Each writes to its own CSV
  (`PatternBot_Hybrid.csv` / `PatternBot_Long.csv` / `PatternBot_Scalp.csv`) so a chart EA holding
  the default `PatternBot.csv` cannot block the tester with error 5004. Always click **Load**,
  set the deposit on the Settings tab, and verify the banner and all three hashes before trusting
  a run. If the tester reports `Cannot open log file ... error 5004`, first check the `.set` for
  `\r\r\n` line endings (CRCRLF) — a stray CR in every input value makes `LogFileName` an invalid
  filename; the three Phase B presets were normalized to clean LF on 2026-11-19. If endings are
  clean but the file is locked, remove PatternBot from all charts and restart MT5, then retry.
- **Promotion gate — steps 1–3 DONE (2026-11-19), 4–5 still required:**
  1. ~~Run both dump scripts in MT5 on XAUUSD.~~ **DONE** — real dumps produced.
  2. ~~`.\\venv\\Scripts\\python.exe -m research.parity_long` -> **PASS**.~~ **DONE** — 480 rows.
  3. ~~`.\\venv\\Scripts\\python.exe -m research.parity_scalp` -> **PASS**.~~ **DONE** — 120 rows
     (initial FAIL was stale M5 cache holding a forming bar; `research.data` now drops it).
     Baseline `research.parity` also PASS (480 rows).
  4. Backtest the three new presets; label generated-tick scalp results PROVISIONAL.
     **HYBRID done (13:35):** 1,453.50 USD (+45.35%), 2 core-SHORT fills only — architecture PASS,
     long/scalp unvalidated (0 fills; scalp blocked by 20-pt spread cap vs 50-pt actual spread).
     **Long_Core_Only done (13:40):** flat 1,000.00 — 46 BUY attempts, `long_votes=0` even at
     0.52, 0 fills. Long code path OK; long model NOT validated (near-random), not promoted.
     **Scalp_M5_Only done (13:42):** flat 1,000.00 — 210 decisions, all blocked by the 20-pt
     spread cap (actual 50), 0 fills → **inconclusive**, scalp model NOT validated. All three
     Phase B backtests are now complete; no candidate is promoted. Frozen baseline remains the
     only validated model.
  5. Demo forward test only; **no live deployment**.
- **Tooling notes:** `research.data` now retries shorter MT5 windows on `Invalid params`
  (365d M5 failed, 182d worked) **and drops the still-forming current bar** so caches match the
  MQL5 dump scripts' closed-bar `CopyRates(shift >= 1)`. Local training used
  `python -m research.train_long` / `train_scalp`; Colab notebooks remain available.
  `python -m research.export_mql5 --stub --model phase_b` re-stubs long/scalp only and never
  touches the baseline.

---

## Phase C status (2026-11-19) — Baseline Guard, code complete, validation pending

Full operator guide: `PHASEC_QUICKSTART.md`. This phase is **risk/discipline only** — no model,
feature, vote, threshold or parity change. The frozen baseline `52cb3372828cca11` remains the
only validated model; Phase B candidates remain unpromoted.

- **User intent:** "this EA doesn't take too greedy following our company baseline". Max
  **2 entries/day** normally; on high probability allow **2 more** — one "best chance" and one
  **hedge if needed". Also add **TP control** so emotional early profit-taking cannot turn a
  winner into a loss.
- **Master switch `UseBaselineGuard=false` (default).** When off, every new Phase C path returns
  immediately and the EA is behaviorally identical to the validated baseline. Do not turn it on
  in the validated preset.
- **Daily budget:** `BaseTradesPerDay=2` total across core + scalp + hedge (pending orders count
  as entries). High conviction = M30/H1/D1 unanimous and each vote beyond threshold by
  `ConvictionMargin=0.03` (SELL p<=0.42 / BUY p>=0.58); W1 excluded (never votes in tester).
  Latching `HIGH_CONVICTION` adds `ConvictionBonus=2` slots: one `BEST_CHANCE` (same-direction
  re-entry, once/day, modes 0-3 only) and one `HEDGE` (opposite, same lot, once/day, all modes).
- **Hedge:** floats >= `HedgeTriggerUSD=50`, magic `123458`, fixed SL 10 / TP 20, hard exit after
  `HedgeMaxHoldBars=8` M30 bars, never hedges a hedge. Verified demo account is
  `ACCOUNT_MARGIN_MODE=2` (HEDGED), so this is a genuine separate position.
- **Loss / TP discipline:** peak-DD kill switch 10%, consecutive-loss halt 3, free-margin floor
  50%, daily target 3%, give-back guard 50% of daily peak, manual-exit logging + 4-bar revenge
  cooldown, optional `DailyHaltCloseAll`. Fixed TP 30 is preserved — no scale-out.
- **Broker lot floor:** XAUUSD min/step = 0.1 / 0.1; no smaller gold symbol exists on this demo.
  An equity-scaled sub-0.1 ladder is impossible here — do not promise one.
- **Files:** `PatternBot.mq5` (input group 10 + helpers + OnTick integration),
  `PhaseC_Snipe_Guard.set`, `PhaseC_Snipe_Guard_Tight.set`, `PHASEC_QUICKSTART.md`.
- **Verification done:** compile 0 errors / 0 warnings; model hashes re-checked
  (`52cb3372828cca11` / `baa9861555a900ee` / `37decbc533ee0bb3`); presets clean LF.
- **Backtest attempt 2026-11-19 14:37 (VOID for Phase C):** the run the user reported finished was
  **not a guard test** — banner showed `BaselineGuard: OFF`, `Core : OFF` + `Scalp : ON`, single
  day 2026-11-18 real ticks, `LogFileName=PatternBot.csv`. Result **flat 1,000.00 USD**: 275 M5
  votes, 210 decisions, all 210 blocked by `max_spread=20, spread=50`, 0 fills, no Phase C events.
  It is effectively a repeat of the Phase B scalp inconclusive run, caused by not loading the
  intended preset (auto-saved `PatternBot.set` reused). It neither validates the guard nor
  reproduces the OOS regression. Details in `changelog.md`.
- **14:43 repeat + fix:** a second run was identical — same stale scalp-only config, flat 1,000.00.
  Root cause: the auto-saved `PatternBot.set` held those inputs, and the old OOS preset predates
  Phase B/C so its Load cannot reset `EnableCore` / `EnableScalp` / `UseBaselineGuard`. Created
  `PatternBot_Snipe_GuardOFF_Regression.set` with **all 84 EA inputs explicit**
  (`EnableCore=true`, `EnableScalp=false`, `UseBaselineGuard=false`, thresholds 0.55/0.45,
  `LogFileName=PatternBot_Regression.csv`) and copied it over `PatternBot.set`. Use it for the
  guard-OFF regression; deposit $1,000 and dates 2026-08-01 → 11-18 are Settings-tab values.
- **OOS regression: DONE 2026-11-30 (PASS).** Use
  `PatternBot_Snipe_LegacyRisk_Regression.set` (`MaxTotalLots=0`, `MaxDailyLossPct=0`,
  pre-Phase-B risk behavior); the older `PatternBot_Snipe_GuardOFF_Regression.set` has
  0.5 / 5.0 and produced 2,040.22, not the validated 1,831.42.
  **Still pending:** guard-ON and tight-limit backtests; then demo forward test only.
  **No live deployment.** There is no tester automation in this project — these are manual
  MT5 steps.

---

## Phase D status (2026-11-19) — news scoring + blackout, code complete, validation pending

Full operator guide: `PHASED_QUICKSTART.md`. This is an **opt-in candidate layer**, not a model
change or a promotion. The frozen baseline `52cb3372828cca11` and all Phase B/C results stand.

- **User intent:** an economic-news layer for the selected symbol. Confirmed choices:
  fundamental : technical = **1.5 : 1** normally and **2 : 1** near HIGH-impact news; HIGH
  impact and symbol currency only (USD for XAUUSD); **30 min before / 15 min after** an event
  blocks entries and cancels pending limits (open positions keep their normal SL/TP); CSV
  export + tester support required.
- **Files:** `MQL5/Include/NewsCalendar.mqh` (`CNewsFilter` — CSV load, live calendar load,
  blackout, fundamental score), `MQL5/Scripts/NewsCalendarExport.mq5` (CSV snapshot writer),
  `MQL5/Experts/PatternBot.mq5` (input group 11, 14 inputs, `NewsBlendProbability`, blackout in
  `PhaseCEntryOK`, pending cancellation in `OnTick`, banner + dashboard + `NEWS_*` CSV rows).
- **Compile PASS:** both new files and the EA at **0 errors / 0 warnings**. Model hashes verified
  unchanged (`52cb3372828cca11` / `baa9861555a900ee` / `37decbc533ee0bb3`).
- **Key API facts for this MQL5 build:** importance is `MqlCalendarEvent.importance`
  (`CALENDAR_IMPORTANCE_HIGH` = 2), **not** `MqlCalendarValue.impact_type`; values use
  `HasActualValue()/GetActualValue()`, `HasForecastValue()/GetForecastValue()`,
  `HasPreviousValue()/GetPreviousValue()`; `MqlCalendarValue.time` is already trade-server time
  (no GMT offset); `CalendarValueHistory(vals, from, to, NULL, currency)`. `StringTrimLeft`,
  `StringTrimRight` and `StringToLower` take the string **by reference**.
- **CSV:** `Terminal\Common\Files\NewsCalendar.csv`, header
  `time_epoch,currency,impact,title,forecast,prev,actual`; impact 0/1/2; `NA` for missing.
  Tester has no calendar API, so the CSV must be exported first from a connected chart.
- **Loader bug found & fixed (16:20–16:30 VOID runs):** the exported CSV was valid (UTF-16 LE,
  3,714 rows, all 7 fields, no embedded commas/quotes), but `LoadCsv()` consumed only **one** field
  of the 7-field header. In `FILE_CSV` mode `FileReadString()` stops at the comma, so every data
  row shifted six fields and `StringToInteger("USD")` always returned 0 → banner `events 0`,
  `source NONE`, zero `NEWS_*` rows. `PatternBot_News.csv` was byte-identical to
  `PatternBot_Regression.csv`. Rewrote `NewsCalendar.mqh` with `ParseCsvHandle()` that skips to the
  first epoch token (>1e9) and reads exactly 7 fields per row; `LoadCsv()` now tries
  Common/local × Unicode/ANSI and logs `NEWS CSV LOAD: <file> rows=N source=...`.
  **Require `rows > 0` before trusting a news run.** The 16:30 run also showed `Scalp : ON`
  because `PhaseD_News_Guard.set` had `EnableScalp=true`; fixed to `false` with a dedicated
  `LogFileName=PatternBot_NewsGuard.csv`. `PatternBot.set` re-neutralized (guard/news OFF,
  scalp OFF). Both files recompiled 0/0; all key presets 98/98, no CRCRLF.
- **16:20 / 16:27 / 16:30 runs are VOID for Phase D:** 5,250.58 USD with 49,219,649 ticks /
  10,178 bars and first banner `2026.01.08` (wrong modeling/window), byte-identical news CSV,
  and a contaminated guard run (1,592.10 USD, Scalp ON, news inactive). The mandated OOS
  regression is still NOT reproduced — see `changelog.md` for the full analysis.
- **2026-11-21 05:16 news+guard run reviewed — NOT a validation:** banner was fully
  correct (SNIPE, no OVERRIDE, hash `52cb3372828cca11`, Core ON / Scalp OFF, Guard ON,
  News ON `events 3714 source=COMMON/UNICODE`, -30/+15 blackout), $1,000, Every tick,
  2026-08-01 → 11-17. **Final 894.80 USD (−105.20)** vs baseline OOS 1,831.42.
  CSV: 1,285 decisions (**799 SELL / 486 BUY** vs baseline 100 all-SELL — news blending
  changed the signal character), 119 `NEWS_BLOCK`, 6 `PENDING_SET` / 24
  `PENDING_FAILED` all `[Invalid price]`, one fill −102.70 SL. The guard's 10% DD
  kill switch latched 08-06 (894.80 vs floating peak 1030.50 = 13.2%) and skipped
  **1,116** signals through 11-17 — the EA was dead for ~3.5 of 4 months. Because
  the guard/news-OFF regression was never run first, news and guard effects cannot
  be isolated; **Phase D remains unvalidated, nothing promoted**. Details in
  `changelog.md`.
- **2026-12-01/02 news-only run reviewed — candidate only:** only the 22:51:37 run completed
  (`20261201.log` → `20261202.log`), returning **3,258.75 USD** on $1,000. Banner was
  correct: SNIPE, no OVERRIDE, hash `52cb3372828cca11`, Core ON / Scalp OFF, **Guard OFF**,
  News ON `events 3714 source CSV`, every tick, 2026-08-01 → 11-18. CSV:
  1,285 decisions (**799 SELL / 486 BUY**), 51 trades (**19 TP / 32 SL**; 35 SELL = 12 TP /
  23 SL, 16 BUY = 7 TP / 9 SL), 248 pending set / 369 failed, 109 `NEWS_BLOCK`, 77
  blackout start/end, **236 `daily_loss_halt` SKIPs**, no Phase C guard events. It used
  `MaxTotalLots=0.5` / `MaxDailyLossPct=5.0`, **not** the legacy 0/0 baseline risk, so it is
  not directly comparable to 1,831.42. The 08:07 regression repeat returned the known
  2,040.22 drift (old 0.5/5 config), and the other news starts were stopped. **Not promoted.**
- **Presets:** `PhaseD_News_Only.set` (news ON, guard OFF), `PhaseD_News_Guard.set` (both ON).
  All existing presets were extended with the 14 news inputs explicitly OFF; every preset now
  covers all **98/98** EA inputs (no missing/duplicate keys, no CRCRLF). `PatternBot.set` was
  neutralized again.
- **Scoring detail:** past events use released actual-vs-forecast; future events use
  forecast-vs-prev only (never the CSV actual) to prevent look-ahead. If no usable event exists,
  the technical probability passes through unchanged. Blended P is what the 0.55/0.45 quorum
  sees. `NEWS_SCORE` rows record `p_tech`, `f`, `blended`, `used`, `NORMAL`/`HIGH`, `fw`, `tw`.
- **Validation order:** (1) **DONE 2026-11-30** — guard-OFF/news-OFF regression reproduced
  **1,831.42 USD** with Modeling = "Every tick", 2026-08-01 → 11-18, $1,000, using
  `PatternBot_Snipe_LegacyRisk_Regression.set`; (2) run `NewsCalendarExport.mq5` on the
  demo chart and confirm `NEWS EXPORT DONE: N events` with N > 0; (3) **PARTIAL 2026-12-02** -
  `PhaseD_News_Only.set` completed once at **3,258.75 USD** (candidate, not promoted; earlier
  attempts were stopped); (4) `PhaseD_News_Guard.set` — **not run**; (5) demo forward test only.
  **No live deployment.** Phase D remains unpromoted unless it passes a full walk-forward + OOS
  comparison.

---

## Phase E status (2026-11-27) — bridge CODE BUILT, demo forward pending

**Source of truth: `PLAN.md`.** Six dated plans are recorded there. As of 2026-11-27,
`PLAN-2026-11-20-02` (Phase E-0) is **DONE** (code + presets + compile PASS; tester regression
still pending), `PLAN-2026-11-20-03/-04` are **CODE BUILT** (EA compile PASS, bridge round-trip
PASS; demo forward pending), and `PLAN-2026-11-20-05/-06` are code-built but **NOT PROMOTED**.
Read `PLAN.md` before doing any Phase E work.

- **`PLAN-2026-11-20-01` (Phase D):** re-run the news + guard validation after the CSV loader fix.
  Regression must reproduce **1,831.42 USD** (Every tick, 2026-08-01 → 11-18, $1,000) before any
  news run is trusted. Manual MT5 steps; still pending.
- **`PLAN-2026-11-20-02` (Phase E-0) — prerequisite:** add `input int MinStopDistancePoints = 0`
  to `PatternBot.mq5` (group 2). Default `0` = **legacy** so validated backtests stay byte-identical.
  Scope = **pending price + SL/TP floor**; the pending price is adjusted first, then SL/TP are
  derived from that final price. Fixes the `[Invalid price]` rejections caused by the 1-point
  clamp in `PlacePending()` (lines 1119/1125), e.g.
  `failed sell limit 0.1 XAUUSD at 4083.72 sl: 4093.72 tp: 4053.72 [Invalid price]`.
  Adding `200` changes pending prices and invalidates the old equity curves — full re-validation
  required. All presets go 98 → 99 explicit inputs.
- **`PLAN-2026-11-20-03` (Phase E, CODE BUILT):** external AI brain. `MQL5/Experts/PhaseEBridge.mq5`
  (+ `.ex5`, compile **0 errors / 0 warnings**) writes `snapshot_<seq>.json` atomically per closed
  M30 bar and validates `decision_<seq>.json` (schema/sequence/bar/age/confidence) before executing
  a SNIPE-style limit, magic `123459`. Python returns only a score; the EA keeps all execution,
  lot, SL/TP and daily-limit authority. Link/brain down → **no entries** (fail-closed).
  `brain/bridge/decision_service.py` + `forwarder.py` implement the other side; selftest and a
  synthetic snapshot→decision round-trip PASS. `LiveTrading=false` by default; demo forward only.
- **`PLAN-2026-11-20-04` (Phase E deployment, CODE BUILT):** `brain/bridge/forwarder.py` watches
  `MQL5\Files`, caches by sequence, writes decisions atomically, and supports both `--local`
  (verified end-to-end) and `--vps-url` + shared token (PLAN-04). VPS deployment, TLS/VPN and
  demo forward test are still pending. Plain HTTP is an **accepted dev-only risk** (snapshots
  carry balance/positions, unencrypted) — add TLS or a VPN before real money. Windows PC must stay
  on with MT5 running 24/7. Demo forward only; **no live deployment**. The AI path has **no
  Strategy Tester equity curve**.
- **`PLAN-2026-11-20-05` (Phase E-L1, CODE BUILT): prompt-based news scorer on the VPS.** Full
  `brain/` package implemented — see `brain/README.md`. **Prompt + few-shot only, no fine-tuning.**
  Built: 448 event→forward-return labels derived from M30 (4h/24h, no look-ahead), a faithful
  deterministic baseline port of `NewsCalendar.mqh`, `prompts/v1.txt` (8 few-shot examples),
  stdlib Ollama client (`temperature=0`), per-event cached scorer + audit log, evaluation
  harness and an offline selftest (PASS). **Baseline finding:** the production heuristic is
  ~random on these labels (4h AUC 0.4999, 24h AUC 0.5210) — an LLM must clearly beat that to be
  adopted. VPS is **CPU only, 2 GB RAM**: `qwen2.5:1.5b` (~986 MB) or `llama3.2:1b` (~0.7 GB)
  canonical tags + 2–4 GB swap (`brain/setup_vps.sh`); 3B/7B/8B will not fit. Python returns a
  **score only** — the EA keeps all execution authority. v1 uses calendar fields only (no
  statement text). Ollama eval on the VPS + bridge integration (PLAN-03/-04) still pending.
  Unpromoted, demo forward only; the Windows PC (~32 GB) could host a larger model later, but that
  changes topology and needs a new decision.

**Full PatternBot-vs-AI comparison (2026-11-27):** the user asked for every prediction and result
from both sides. The deliverable is `comparison/COMPARISON_REPORT.md` (all 135 side-by-side
predictions + verdict), `comparison/all_predictions.csv` (135 rows, all fields), and
`comparison/summary.json`; regenerate with
`python -m brain.bridge.decision_service --events` →
`python -m comparison.compare_baseline_vs_ai` → `python -m comparison.write_report`.
Result: Kaggle LoRA emits a constant `-1.0` on all 135 holdout events (AUC 0.500/0.500), while
PatternBot's deterministic scorer gets 0.5751/0.5063; 135/135 bridge decisions match the model.
The bridge is connected and works but the model has no signal — **NOT PROMOTED**, baseline frozen.

**Order of work:** Phase D validation → MinStop input → build Phase E EA + brain (VPS/forwarder)
→ prompt-based news scorer + labeled evaluation → demo forward test only. Never modify the frozen
baseline `52cb3372828cca11`.

---

## Notifications (WhatsApp) — 2026-12-09, code complete, not deployed

**The EA cannot notify anyone.** `PatternBot.mq5` and `PhaseEBridge.mq5` contain zero
`SendNotification` / `WebRequest` / `Alert` / `SendMail` calls, and MQL5 has no native WhatsApp
API. Adding `WebRequest` would need new inputs in all ~30 presets (the drift that caused several
VOID runs) and never fires in the Strategy Tester. So notifications live entirely outside the EA.

- **Split:** the VPS holds the WhatsApp credential; the trading PC only posts text to it.
  `brain/notify/open_orders.py` (PC) polls `positions_get()` and POSTs to
  `brain/gateway/wa_service.py` (VPS), which owns provider + token + rate limit + dedupe.
- **Why polling, not the CSV:** the EA logs `ORDER_FILLED` only for market orders; SNIPE/scalp
  entries are pending limits that log `PENDING_SET` and nothing on fill. `positions_get()` is the
  only source that sees both, and the only place `price_open`/`sl`/`tp`/`volume` are authoritative.
- **Message:** lot, side, open, SL, TP, ticket, layer, R:R, plus an optional `reason` line folded
  from the EA's `VOTE`/`DECISION`/`PENDING_SET`/`NEWS_SCORE`/`HIGH_CONVICTION`/`HEDGE_TRIGGER`/
  `RSI_LEVELS` rows. No new EA fields were invented.
- **Known blocker:** while attached, the EA holds its CSV with `FILE_WRITE|FILE_CSV|FILE_SHARE_WRITE`
  (line ~631), which grants **no read sharing**, so a second process gets `Permission denied`.
  The watcher therefore sends details **without** the reason during live operation. The fix is one
  flag (`FILE_SHARE_READ`) but it needs a recompile + chart re-attach and restarts the demo-forward
  CSV — **not applied, pending user approval**.
- **Deployment:** `brain/gateway/README.md` (systemd unit, Caddy TLS, Tailscale, ufw, provider
  keys). Bind defaults to `127.0.0.1`; `WA_GATEWAY_TOKEN` is mandatory; plain HTTP off-box is
  dev-only. Providers: `stdout`, `callmebot`, `twilio`, `meta` (Cloud API — needs an approved
  template outside the 24 h window), `webhook`.
- **JS library route (`WA_CHANNEL=whatsapp_js`, 2026-12-09 12:15):** a Node sidecar
  `brain/gateway/whatsapp_js/server.js` (Baileys **7.2.0**, pinned; no Chromium) holds a
  QR-paired WhatsApp Web session and serves loopback `POST /send`, `/health`, `/qr`,
  `/logout` behind `WA_JS_TOKEN`. The Python gateway calls it as provider `whatsapp_js`
  (`WA_JS_URL` default `http://127.0.0.1:3001/send`, `WA_JS_TO` digits-only E.164). Unpaired
  -> sidecar `503` -> gateway `502` -> the PC watcher does **not** mark the ticket sent, so
  the alert is retried; there is no queue. Session dir `brain/gateway/whatsapp_js/auth/` is
  gitignored and holds credentials. Unofficial library => WhatsApp ToS/ban risk at high
  volume; `meta` stays the zero-risk alternative with no code change. Pairing is a one-time
  QR scan (WhatsApp > Linked devices); `GET /qr` returns the raw code when the journal
  mangles it.
- **Verification:** gateway 14/14 offline checks PASS, watcher `--selftest` + `--send-test` through
  a real local gateway PASS, watcher fake-position e2e 8/8, sidecar 18/18 (real QR issued),
  fail-closed chain 9/9. No EA/preset/model change; hash `52cb3372828cca11` untouched.
- **Start it:** `.\\venv\\Scripts\\python.exe -m brain.notify.open_orders --loop --interval 5
  --channel webhook --webhook-url <vps>/notify --webhook-token <secret> --prime` (run from
  `venv`, not `.venv-lora`).
- **Transaction format (2026-12-24):** every WA transaction/message starts with one of
  `Pattern bot open`, `Harmonic bot open`, `Volume bot open` (`brain/notify/bot_labels.py`,
  keyed by magic: Pattern `123456/123457/123458`, Harmonic `223460/223461`, Volume `223462`).
  The watcher watches Pattern + Harmonic position magics; Harmonic/Volume are scan-only /
  analysis-only (their "open" rows are logged candidates/analysis, not fills). All three
  report messages and the gateway `/order` formatter use the same labels; the two research
  EA CSVs append a `bot` column. PatternBot EA and hash `52cb3372828cca11` untouched.
- **Local `.env` (PC):** `brain/notify/open_orders.py` and `brain/notify/pattern_report.py`
  auto-load `MQL5/Scripts/Python/.env` (gitignored) for `WA_WEBHOOK_URL` / `WA_WEBHOOK_TOKEN`;
  you can set them there instead of exporting in PowerShell. Do not commit secrets.
- **Gateway host port:** VPS compose maps `0.0.0.0:8081:8080` (`brain/gateway/docker/docker-compose*.yml`)
  because `8080` may be occupied on the VPS; restrict inbound `8081` to trusted IPs (cloud SG/UFW).
- **Auto-start + dead-bot watchdog (2026-12-19):** `brain/notify/start_watcher.ps1` (reads local
  gitignored `watcher.env.ps1`, restarts on exit) + `start_watcher.cmd` wrapper +
  `register_startup_task.ps1` (Scheduled Task, default AtLogOn). The watcher sends `POST /heartbeat`
  on init and every `--heartbeat-interval` (default 60s) to the VPS gateway (`/notify` -> `/heartbeat`,
  same token). Because the PC is usually NATed, liveness is PC->VPS (not VPS->PC). Gateway
  (`brain/gateway/wa_service.py` v1.1) tracks last heartbeat per node; if no heartbeat within
  `WA_HEARTBEAT_TIMEOUT` (default 120s) it sends one **BOT DEAD / NO HEARTBEAT** alert and stops
  alerting until a heartbeat returns (init/recovery), then re-arms. Env: `WA_HEARTBEAT_TIMEOUT`,
  `WA_HEARTBEAT_NOTIFY_RECOVERY`, `WA_HEARTBEAT_NOTIFY_INIT`. Monitoring only; no EA/preset/model
  change.

---

## HarmonicBotResearch (research, 2026-12-22/23) - NOT PROMOTED

- **EA:** `MQL5/Experts/HarmonicBotResearch.mq5/.ex5` (v1.20, separate from `PatternBot.mq5`;
  no `PatternModel`/hash `52cb3372828cca11` changes). Default `ScanOnly=true`, `LiveTrading=false`.
  Uses `MQL5/Include/HarmonicPatterns.mqh` (confirmed fractal pivots, no lookahead).
- **Indicator match % (logged per CANDIDATE):** trend structure `HH/HL=UP, LH/LL=DOWN, else RANGE`
  (confirmed pivots), `harmonic score` (>= minScore), `volume spike` (tick volume > `InpVolSpikeMult` x
  SMA(`InpVolPeriod`), MT5/XAUUSD proxy), `candle confirmation` (directional real body). Logs
  `trend,trend_ok,harmonic_ok,volume_ok,candle_ok,match_count,match_pct,volume_ratio,score_pct` to
  `MQL5/Files/HarmonicBotResearch.csv`.
- **Preset:** `MQL5/Presets/HarmonicBotResearch_ScanOnly_H1.set` (H1, scan-only).
- **Report:** `brain/notify/pattern_report.py` reads EA log + `harmonic_scan.csv` + PatternBot reference
  and sends **3 separate WA messages** (`open-order`, `probability`, `indicator-match`) via VPS webhook
  (`PC -> VPS -> WhatsApp`). `--dry-run` prints only; `--only open|probability|indicator|all`.
- **Status:** research only / scan-only. NOT validated, NOT promoted, no live deployment.

## CI/CD (GitHub Actions) — 2026-12-12, first run executed (CI green, CD gated on secrets)

Two workflows in `.github/workflows/` cover the **notification stack only** — the only part of
this repo that a Linux runner can deploy:

- **`ci.yml`** (every push + PR): byte-compiles `brain/`, `comparison/`, `research/` and the
  top-level modules; imports `brain.gateway.*`; runs `open_orders --selftest`; `npm ci` +
  `node --check server.js`; builds **both** Docker images without pushing; parses all three
  compose files; rejects CRLF in `.sh`/`.yml`; runs `dev/check_workflows.py` (catches duplicate
  YAML keys, which GitHub otherwise only reports at runtime).
- **`deploy.yml`** (push to `master` touching `brain/gateway/**`, tags `v*`, or manual
  dispatch): builds and pushes `ghcr.io/<owner>/patternbot-wa-gateway` and
  `.../patternbot-wa-js`, then copies `docker-compose.ghcr.yml` + `deploy_remote.sh` to the VPS
  and runs `WA_TAG=<immutable tag> bash ./deploy_remote.sh` over SSH. The remote script pulls,
  recreates, waits for the gateway health check, prints container logs on failure and records
  the installed tag in `.deployed_tag`.

Not deployed, by design: `PatternBot.mq5`, the `.set` presets and the frozen model (no
MetaEditor on the runner, and they live outside this repo), plus
`brain/notify/open_orders.py` (needs `MetaTrader5` and a live terminal, so it stays on the
trading PC).

Required secrets: `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY`; optional `DEPLOY_PORT`,
`DEPLOY_PATH`, `GHCR_PULL_USER`, `GHCR_PULL_TOKEN` (only while the packages are private). The
deploy job uses `environment: production`, so an approval gate can be added without editing the
workflow. Full runbook: `brain/gateway/docker/CI-CD.md`.

**State (first run `2a7dc09`, 2026-12-12 23:54 UTC):** CI is **green** — python compile/import/
selftest, `npm ci` + `node --check`, **both Docker images built**, all three compose files parsed,
LF check and `dev/check_workflows.py` all passed. The deploy workflow ran too: the `build` job
published `ghcr.io/frmnxhken/patternbot-wa-gateway` and `...-js` successfully, and the `deploy`
job stopped at its **Check deploy configuration** step because `DEPLOY_HOST`, `DEPLOY_USER` and
`DEPLOY_SSH_KEY` do not exist yet — the designed fail-closed behaviour, no image pull or SSH
attempt was made. Both GHCR packages were created **private** (unauthenticated API returns 401),
so either set Package settings → *Change visibility* → Public, or add `GHCR_PULL_TOKEN`
(+ optional `GHCR_PULL_USER`) before the first real deploy. All of `brain/gateway/`, `dev/`,
`.github/` and `.gitattributes` are now committed and pushed, so the pipeline exists on GitHub.

---

## Directory Structure

```
.
├── main.py              # Original Python live bot (ENABLE_TRADING = True by default)
├── Indicators.py        # Pure-Python indicator math: Bollinger Bands, RSI, Parabolic SAR (NumPy)
├── Logger.py            # TradeLogger: rotating file log (bot.log) + CSV event log (transactions.csv)
├── requirements.txt     # MetaTrader5, numpy, scikit-learn
├── .github/workflows/   # CI: compile/build/validate; CD: GHCR images + SSH deploy
├── dev/                 # Developer tooling: workflow/deploy-file validator (not imported by the bot)
├── .gitattributes       # Forces LF for *.sh/*.yml so Windows checkouts cannot break Linux bash
├── research/            # ML research pipeline (data, features, labels, train, export, parity, Colab)
├── brain/               # Phase E-L1 prompt news scorer: labels, eval harness, Ollama client, prompts
│   ├── gateway/         # VPS WhatsApp gateway (stdlib HTTP; /notify + /health; token, dedupe, rate limit)
│   │   └── whatsapp_js/ # Node + Baileys sidecar: QR-paired session, loopback POST /send (auth/ is gitignored)
│   └── notify/          # PC-side watcher: positions_get() -> one message per opened position
├── .env.example         # Template for MT5 / HF / WA_* keys (real .env is gitignored)
├── PHASEB_QUICKSTART.md # Phase B operator guide (dual layers, unpromoted candidate models)
├── PHASEC_QUICKSTART.md # Phase C operator guide (Baseline Guard, opt-in)
├── PHASED_QUICKSTART.md # Phase D operator guide (news scoring + blackout, opt-in)
├── PLAN.md              # Dated plan log (Phase D validation, E-0 MinStop, E AI brain, VPS, prompt scorer)
├── bot.log              # Runtime rotating log (generated)
├── transactions.csv     # Structured event log (generated)
├── research_colab.zip   # Generated upload bundle for Google Colab
├── venv/                # Python virtual environment (do not edit)
├── __pycache__/         # Python bytecode cache (generated)
└── UnitTests/           # MetaQuotes' standard MQL5 library unit tests (NOT tests for this bot)
    ├── Alglib/          # MQL5 ALGLIB interface/class tests
    ├── Fuzzy/           # MQL5 Fuzzy library tests
    ├── Generic/         # MQL5 standard collection tests (ArrayList, HashMap, trees, etc.)
    └── Stat/            # MQL5 statistics/distribution library tests
```

The `UnitTests/` tree consists of stock MetaQuotes `.mq5` test scripts shipped with the
terminal's standard library; they are unrelated to the Python bot and are not run by it.

MQL5 files live in sibling folders of the terminal's `MQL5/` tree (outside this directory):

```
MQL5/Experts/PatternBot.mq5       # quorum + dual-layer EA (modes 0-6, Phase C guard; live ON by default)
MQL5/Scripts/DumpFeatures.mq5     # parity dump; places no trades
MQL5/Scripts/DumpFeaturesLong.mq5 # parity dump for the long candidate; no trades
MQL5/Scripts/DumpFeaturesScalp.mq5# parity dump for the M5 scalp candidate; no trades
MQL5/Include/PatternFeatures.mqh  # MQL5 mirror of research/features.py + PF_BbMid() helper
MQL5/Include/PatternModel.mqh     # FROZEN validated baseline 52cb3372828cca11 - do not edit
MQL5/Include/PatternModel-old.mqh # byte-identical rollback copy of the baseline
MQL5/Include/PatternModelLong.mqh # unpromoted long candidate baa9861555a900ee
MQL5/Include/PatternModelScalp.mqh# unpromoted M5 scalp candidate 37decbc533ee0bb3
MQL5/Include/RsiLevels.mqh        # standalone per-TF RSI over/oversold level math (group 12)
MQL5/Include/SwingPatterns.mqh    # swing detector engine + scoring + alias registry (group 13)
MQL5/Scripts/SwingScan.mq5        # historical swing calibrator; no trades, writes a CSV report
MQL5/Profiles/Tester/             # .set presets (baseline, Phase B, Phase C)
MQL5/Files/                       # EA logs + features_dump.csv
```

---

## Key Modules

### `Indicators.py` — indicator math (no MT5 calls)
- **`BoulingerBands`** (note the spelling): period 20, deviation 2.0, middle line = SMA of
  closes. Methods: `sma()`, `middle()`, `bands()` (lower/mid/upper, population std to match
  MT5's `iBands`), `body_share()` (static; fraction of a candle body above/below the middle
  line), and `count_touches()` (how many prior candles reached the middle line).
- **`RSI`**: Wilder's smoothing, defaults period 14 / overbought 80 / oversold 20.
  `calculate()` returns the RSI of the last close; `signal()` maps it to `"BUY"`, `"SELL"`
  or `None`. Needs ~150+ candles for the smoothing to settle.
- **`ParabolicSAR`**: Wilder SAR, defaults step 0.02 / max 0.2. `calculate()` returns
  `(sar_values, is_long)` arrays; `state()` returns the latest value, trend
  (`"BUY"` = dots below price, `"SELL"` = dots above price) and bars since last flip.
- All arrays are NumPy, oldest element first. These classes are intentionally side-effect
  free so they can be unit-tested independently of the terminal.

### `Logger.py` — `TradeLogger`
- Writes human-readable lines with tags (e.g. `[TRANSACTION][BUY][XAUUSD] = ORDER_FILLED ...`)
  to `bot.log` via a `RotatingFileHandler` (1 MB, 3 backups), and also prints to console.
- Writes a row per event to `transactions.csv` with fields:
  `time, event, symbol, direction, volume, price, sl, tp, retcode, ticket, profit, note`.
- Event categories: transaction events (`ORDER_*`, `POSITION_*`, `SIMULATED`), decision
  events (`DECISION`, `NO_TRADE`, `SKIPPED`), and lifecycle (`START`, `STOP`).
- Log files are created next to `Logger.py` (the script directory), not the CWD.

### `main.py` — `Bot(BoulingerBands)` and entry point
- **Connection**: `connect()` calls `mt5.initialize(path=TERMINAL_PATH)` (terminal at
  `C:\Program Files\MetaTrader 5\terminal64.exe`); `login()` uses credentials from
  environment variables `MT5_LOGIN`, `MT5_PASSWORD`, `MT5_SERVER`, or falls back to the
  account already logged into the terminal. Order: initialize → login → `symbol_select()`.
- **Main loop** (`Bot.main()`): every ~0.8 s it checks the RSI (absolute signal), then
  either executes a pending Bollinger entry or checks for a new Bollinger signal, then
  reconciles position state, and prints a status line every 30 s. `Ctrl+C` shuts down
  cleanly via `shutdown()`; unexpected exceptions are caught and also shut down MT5.

---

## ML pattern pipeline and MQL5 EA (new)

`research/` contains the training pipeline for the ML "pattern reader". It is deliberately
separate from the original Python bot and never places orders.

- **`config.py`** — single source of truth for timeframes, 12-feature order, label horizon,
  thresholds, quorum, freshness, trading defaults and Colab speed caps.
- **`data.py`** — downloads/caches MT5 history for M30/H1/D1/W1 into `research/data/*.csv`.
  Requires a running, logged-in terminal; `--synthetic` writes deterministic fake bars for
  smoke tests only.
- **`features.py`** — canonical 12-feature extraction from the last 240 **closed** bars.
  Mirrored exactly by `MQL5/Include/PatternFeatures.mqh`.
- **`labels.py`** — 24-hour wall-clock outcome, symmetric ±10 barriers, always measured on
  the M30 reference series so W1/D1 bars cannot leak future price action into a label.
  Time-based train/validation split with a 24 h purge/embargo; expanding walk-forward folds.
- **`train.py`** — pools samples from all four TFs, fits a logistic baseline and a
  gradient-boosted tree classifier, verifies the exported arrays reproduce sklearn exactly,
  exports `MQL5/Include/PatternModel.mqh`, and saves `research/models/` artifacts.
- **`export_mql5.py`** — generates pure-MQL5 static tree arrays + sigmoid (`PatternPredict()`).
  No DLLs/ONNX/Python are needed in the tester. `export_stub()` writes a neutral P=0.5 model
  (all votes abstain) so the EA compiles before the first real training run.
- **`parity.py`** — compares per-TF features/votes dumped by `DumpFeatures.mq5` against
  Python. **Must pass before any backtest result is trusted.**
- **`ColabTrain.ipynb` / `colab_trainer.py` / `pack_data.py`** — free-tier Colab workflow.
  `pack_data.py` zips modules + CSVs; the notebook installs scikit-learn, unzips, trains with
  capped samples (6000/TF) and 40 depth-3 trees (~1 minute on free CPU), then downloads the
  generated `.mqh`. No MetaTrader5 package is needed in Colab.

**Quorum logic in `PatternBot.mq5`:** evaluated on each closed M30 bar. Each of M30/H1/D1/W1
computes its own features and calls `PatternPredict()`; BUY vote if p > `BuyThreshold`, SELL if
p < `SellThreshold`, else abstain. A trade opens when ≥`Quorum` votes agree in direction.
Inputs: `BuyThreshold`, `SellThreshold`, `Quorum`, `FreshnessX`, `RequireFastTF`. One position
per magic, live mode ON by default (`LiveTrading = true`); all votes/decisions/orders are logged
to `MQL5/Files/PatternBot.csv`.

**Strategy modes (v2.00):** `input ENUM_STRATEGY_MODE StrategyMode` selects `MODE_SCALP_M30`,
`MODE_SNIPE`, `MODE_SHORT_TERM` (the exact validated baseline; default), `MODE_LONG_TERM`
(SL 80/TP 240, trailing, max hold), plus Phase B `MODE_SCALP_M5` (4), `MODE_SNIPE_BI` (5) and
`MODE_HYBRID` (6). `input bool UsePreset = true` makes the mode fill all effective parameters; set
it to `false` to override individual inputs manually (but this also disables SNIPE pending logic).
Modes 0-3 use the **same frozen baseline model**, 12 features and 0.55/0.45 thresholds — they
differ only in exits/frequency/execution. `MODE_SNIPE` keeps the tested signal settings exactly
(Quorum 3, SL 10/TP 30, no cooldown/max-trade filter) and only changes execution to a **pending
BUY/SELL LIMIT at the M30 Bollinger middle** (via `PF_BbMid()` in `PatternFeatures.mqh`), with
`SnipeExpiryBars`, `SnipeDistancePoints` and `SnipeCancelOnOpposite`. Phase B adds independent
core/short/long and M5 scalp layers with their own models (`PatternModelLong.mqh`,
`PatternModelScalp.mqh`) and magic numbers 123456/123457; neither candidate is promoted. Phase C
adds the opt-in `UseBaselineGuard` risk layer (input group 10) with no model/vote/threshold change.

**SWING mode (v2.10, `MODE_SWING` = 7, code complete, NOT validated):** a fully separate,
mutually exclusive strategy: structure (pivot HH/HL vs LH/LL) plus candle-pattern detection on
`SwingSetupTF` (M30) with a `SwingBiasTF` (H1) veto, scored as a percentage
(`total = 0.70*shape + 0.30*context`, gates 70/60) and executed as **pending limit/stop orders**
(magic `123460`). It calls **no** `PatternPredict*()` and touches no feature code, so there is
no parity gate and `52cb3372828cca11` is untouched. 14 detectors (`C1`-`C12` + `S1`/`S2`, ~55
aliases; `C3` doji is context-only); `SwingPatterns` is a comma list that is trimmed,
case-folded and alias-expanded with unknown tokens reported. Gap-based exotics are excluded.
**Ships scan-only** (`SwingScanOnly=true`): every candidate is logged as `SWING_CANDIDATE` and
forward-simulated as `SWING_SCAN` with the frozen `swing_v1` hit definition (+1.0 ATR before
-1.0 ATR within 48 closed M30 bars), reporting three separate metrics (`hit`, `hit_net`,
`exec`). Calibrate with `MQL5/Scripts/SwingScan.mq5` (no cap, Wilson 95% CI, `LOW_SAMPLE`
marking) — the EA's own queue is capped at 256 records, so long tester runs lose rows. Only
after calibration should `PatternBot_Swing_Trade.set` be used, then demo forward only.

**Threshold experiments (2026-11-19):** `input bool OverrideThresholds = false` in
`PatternBot.mq5` lets a tester preset change `BuyThreshold`/`SellThreshold` while
`UsePreset=true`, so all mode exits and SNIPE pending-order execution stay identical to the
validated baseline. Do **not** use `UsePreset=false` for these A/B tests — it forces
`eff_SnipePending=false` and silently disables SNIPE. The OnInit banner appends `(OVERRIDE)`
when active; always verify it together with hash `52cb3372828cca11` before trusting a run.
Tester presets live in `MQL5/Profiles/Tester/PatternBot_Snipe_Thr_*.set`. After recompiling,
the running terminal keeps the old EA cached in the Strategy Tester: re-select the Expert
(another EA, then PatternBot) or restart MT5, otherwise the new input is silently dropped
from the loaded `.set` — see the VOID 06:52 run in `changelog.md`. MT5 also **retains inputs
not present** in a `.set` when switching presets, so `OverrideThresholds=true` can leak into a
later run; verify the banner has no `(OVERRIDE)` when loading a baseline preset. For the
out-of-sample run use `MQL5/Profiles/Tester/PatternBot_Snipe_Low1k_OOS.set`, which explicitly
resets `OverrideThresholds=false`.

**When to retrain (policy):** Do **not** retrain for Phase A. The modes are strategy-layer changes
that all share the current validated model; retraining would change the model hash, invalidate
parity, and break the requirement that `MODE_SNIPE` match the previous test exactly. Retrain only
for Phase B (true M1/M5 scalping — new features, short-horizon labels, second model) or as a
deliberate, controlled challenger that folds the refreshed 4-year M30/H1 + 8-year W1 history into
a new model. Never blind-swap a new `PatternModel.mqh` into the validated baseline. Treat any
retrain as a separate candidate and require the full promotion gate: Colab training →
`DumpFeatures.mq5` → `research.parity` **PASS** → recompile both EAs → walk-forward + out-of-sample
backtest → only then promote the model. Keep `PatternModel-old.mqh` as the rollback copy.

**Baseline robustness note:** The validated backtest was heavily one-sided (356 short trades vs.
1 long) and much of the profit came from a single +$1,234.80 trade. This is a robustness flag,
not proof the model is broken. Investigate before retraining: first backtest `MODE_SNIPE` with the
current model and compare the trade-direction distribution against `MODE_SHORT_TERM` — if both
lean ~100% short, the bias is in the signal, not the execution. Only pursue a 2026-regime retrain
after that check, and only through the promotion gate above.

**2026-11-18 investigation result:** the SNIPE check is complete on `2026-01-01 → 2026-08-01`
with the current model (hash `52cb3372828cca11`). Both `MODE_SHORT_TERM` and `MODE_SNIPE` produced
446 SELL decisions vs 1 BUY, so the bias is in the signal, not the execution layer. SNIPE returned
+318.98% on a $1,000 deposit while SHORT_TERM lost money on the same range, so the signal is
profitable but one-sided. This satisfies the precondition for considering a controlled 2026-regime
challenger.

**Planned retrain session (2026-11-18 evening):** train a challenger that folds the refreshed
4-year M30/H1 + 8-year W1 history into a new model; focus the tuning on the short-only vote
imbalance (sampling / label balance / thresholds) while keeping the 12-feature contract and
`research/features.py` ↔ `PatternFeatures.mqh` parity unchanged. Keep `PatternModel-old.mqh` as
the rollback copy. Proceed **only** through the full promotion gate: Colab training →
`DumpFeatures.mq5` → `research.parity` **PASS** → recompile both EAs → walk-forward + out-of-sample
backtest → promote only if the challenger passes. Never blind-swap `PatternModel.mqh`. This is not
Phase B (no M1/M5 features) and does not change the current 12 features or label definition.

**2026-11-19 challenger preparation:** the rollback copy is fixed — `PatternModel-old.mqh` now
holds the validated baseline (hash `52cb3372828cca11`); before this it was only the neutral stub.
`research/config.py` and `MQL5/Scripts/DumpFeatures.mq5` thresholds were aligned to the EA presets'
0.55/0.45 so parity votes reflect EA behavior (no model/feature change). New tooling:
`research.train --diagnose` / `colab_trainer.py --diagnose-only` (read-only label/calibration/vote
report), `--balanced` (stratified up/down sampling per TF within the existing caps), and
`research.data --only M30 H1 D1` (fresh history without shrinking the 8-year W1 cache).
`ColabTrain.ipynb` is now a two-stage diagnose → balanced-train notebook and `research_colab.zip`
was regenerated. Local diagnostic result on the refreshed CSVs (2026-11-19): base rate 0.4696
up, holdout AUC 0.5022, mean P(up) 0.475, votes @0.55/0.45 = 35 BUY / 530 SELL / 2677 ABSTAIN.
Labels are already ~balanced and holdout AUC is ~random, so the one-sided signal comes from the probability
distribution relative to thresholds, **not** from label imbalance; balanced sampling alone is
unlikely to fix it. Any candidate still requires the full promotion gate before replacement.

**2026-11-19 challenger / threshold results:** the balanced Colab model `c2c5e6be1c25213f`
**FAILED** — 0 decisions, flat 1,000 USD — because P(up) collapsed toward 0.5 and no bar
reached quorum 3. The baseline `52cb3372828cca11` was restored and reproduced exactly
(+318.98%, 446 SELL / 1 BUY). Threshold tuning on the baseline: 0.49/0.44 balanced decisions
(66 BUY / 75 SELL) but returned 924.80 USD (−7.52%): all 4 filled BUYs stopped out and SELL
decisions fell from 446 to 75. Buy-only A/Bs with SELL held at 0.45 also failed: 0.50/0.45 →
3,979.56 USD and 0.49/0.45 → 3,873.86 USD vs 4,189.76 baseline. In all three runs the SELL side
is identical (446 decisions, 64 trades, 25 TP / 39 SL, +358.69 gross); every added BUY trade is
a stop-out costing ~100 USD per trade on 0.1 lot. **Threshold tuning is exhausted**: the one-sided
signal is a genuine bearish edge, not a threshold artifact. Keep 0.55/0.45 and move on to
out-of-sample validation. **No model change has been promoted**; the baseline remains active.
Two operational lessons: change only one threshold side per A/B, and W1 casts no votes in the
tester (only ~53 weekly bars < `PF_BARS` 240), so quorum 3 means unanimity of M30/H1/D1.

**2026-11-19 out-of-sample validation PASSED:** with the clean `PatternBot_Snipe_Low1k_OOS.set`
(SNIPE, `OverrideThresholds=false`, no `(OVERRIDE)` banner), the baseline `52cb3372828cca11`
returned **1,831.42 USD (+83.14%)** on $1,000 over 2026-08-01 → 2026-11-18. All 100 decisions
were SELL (0 BUY) — 15 filled trades (6 TP / 9 SL), +90.53 gross — confirming the short-only
edge generalizes out-of-sample. W1 again cast no votes. The baseline is validated in-sample and
out-of-sample; no retrain or promotion is pending. Next step is higher-balance ($10k) or demo
forward testing, not model changes.

---

## Google Colab runbook (free tier)

Upload **exactly two files** — never upload `.env`, credentials, `venv/` or the whole project:

1. **`research/ColabTrain.ipynb`** — the notebook itself (Colab: *File → Upload notebook*).
2. **`research_colab.zip`** — project-root bundle containing the `research/` modules and the
   four real CSVs. Regenerate locally if history changed:
   `.\\venv\\Scripts\\python.exe -m research.pack_data`

Steps:

1. Open https://colab.research.google.com and sign in.
2. *File → Upload notebook* → select `research/ColabTrain.ipynb`.
3. *Runtime → Change runtime type → CPU* (free default; no GPU needed).
4. Run cell 1 (`pip install scikit-learn numpy`).
5. Run cell 2 → *Choose Files* → select `research_colab.zip` → wait for the unzip output
   listing the research files.
6. Run cell 3 (`%run /content/research/colab_trainer.py`). Expect ~1 minute on CPU: dataset
   build, logistic baseline, GBM metrics, `export verification ... = 0`, walk-forward folds,
   then `=== DONE ===` with the model hash.
7. The notebook downloads **`PatternModel.mqh`** to your browser. If blocked, fetch it from
   the files panel at `/content/research/include/PatternModel.mqh`.
8. Copy that file over `MQL5/Include/PatternModel.mqh` (replacing the neutral stub), then
   compile `MQL5/Experts/PatternBot.mq5` in MetaEditor (0 errors expected).
9. In MT5, drag `MQL5/Scripts/DumpFeatures.mq5` onto an XAUUSD chart. It writes
   `MQL5/Files/features_dump.csv` and places no trades.
10. Back locally: `.\\venv\\Scripts\\python.exe -m research.parity` — **must PASS** before any
    backtest. Re-run `research.data --download` first if new bars appeared in the terminal
    after the CSV export, so the cache covers the dumped bar times.
11. Backtest / walk-forward / demo forward-test `PatternBot.mq5` in the MT5 Strategy Tester.
    Live trading is ON by default, so use a demo account for the forward test.

Troubleshooting: `IndexError: 2` from `pathlib` on `import config` means an older zip is being
used — re-upload the current `research_colab.zip` in cell 2. The config now falls back safely
when the research folder is shallow (`/content/research` in Colab).

---

## Trading Strategy of the original Python bot (as implemented)

**Default instrument:** `XAUUSD`; min lot `0.1`, max lot `0.3` (orders use `min_lot`),
SL = 10 and TP = 30 price units, magic `123456`. One position at a time per magic number.

### 1. Bollinger Bands signal (main, H1)
- **Evaluation window:** only 120–180 seconds before the current H1 candle closes
  (`WINDOW_MIN`/`WINDOW_MAX`). Late signals are ignored.
- **Signal candle** = last *closed* H1 candle:
  - BUY: green candle; ~1/4 of its body (`ratio_target 0.25`, tolerance `±0.10`) lies
    **below** the middle line.
  - SELL: red candle; ~1/4 of its body lies **above** the middle line.
- **Running candle** (forming): must already move ≥ `min_fill` (0.25) × the signal candle's
  body in the trade direction.
- **Prior H1 trend** (`prior_trend()`): 5 candles before the signal candle must show rising
  closes/lows (BUY) or falling closes/highs (SELL), at least 3 steps each, with **zero**
  touches of the middle line (`allowed_touches=0`).
- **Parabolic SAR filter** (`USE_SAR_FILTER = True`, H1): SAR trend must agree with the
  direction (dots below price for BUY, above for SELL).
- **Multi-timeframe confirmation** (`MIN_CONFIRMS = 2` of 3): M30, D1 and W1 each confirm if
  the last closed candle has ~1/8 of its body (`target 0.125`, `tol 0.05`) on the "wrong"
  side of its middle line **and** its own 5-candle prior trend fits. Each rejected setup is
  logged once per `(candle_id, direction)` as `NO_TRADE`.
- On success the decision is locked into `pending = (direction, candle_id)` and execution is
  deferred until the next H1 candle opens (`execute_pending()`), skipped if more than
  `MAX_ENTRY_DELAY = 60 s` late.

### 2. RSI signal (absolute, immediate)
- Checked on every loop on H1 with 200 candles. RSI(14) < 20 → BUY, > 80 → SELL; acts only
  once per candle (`last_rsi_candle`). No other confirmation or SAR filter is applied;
  `enter()` is called immediately.

### 3. Order execution & tracking
- `enter()` → `place_order()` when `ENABLE_TRADING` is True, otherwise logs `SIMULATED`.
- `place_order()` sends `TRADE_ACTION_DEAL` at current ask/bid, `ORDER_FILLING_IOC`,
  deviation 20, `ORDER_TIME_GTC`, comment `bb-bot`, with fixed SL/TP distances; it skips if
  a position with the same magic is already open, and logs `ORDER_SENT` /
  `ORDER_FILLED` / `ORDER_REJECTED` / `ORDER_FAILED` with slippage details.
- `check_positions()` tracks `known_positions` by ticket, logging `POSITION_OPENED` and
  `POSITION_CLOSED` (with profit incl. commission/swap and exit reason: SL, TP, manual,
  program, or unknown).

---

## Configuration & Running

- Dependencies (see `requirements.txt`): `MetaTrader5`, `numpy`, `scikit-learn` and
  `python-dotenv`. The terminal must be installed, running and logged in. A `venv/` is
  present in the project directory.
- Credentials live in a `.env` file next to `main.py`, loaded automatically by
  `research/config.py`: `MT5_LOGIN`, `MT5_PASSWORD`, `MT5_SERVER`, `MT5_TERMINAL_PATH`.
  They can still be supplied as real environment variables instead. Never commit `.env`.
- `MT5_TERMINAL_PATH` overrides the default terminal path (both `main.py` and the research
  config import it from one place). Quoted Windows paths are repaired if `python-dotenv`
  unescapes `\t` in `\terminal64.exe`.
- Download history with `.\\venv\\Scripts\\python.exe -m research.data --download --years 2`.
  W1 automatically uses a 6-year window because the 240-bar warmup needs ~250 weekly bars.
- All strategy parameters (timeframes, thresholds, RSI/SAR settings, magic, window, trading
  on/off) are module-level constants at the top of `main.py` — adjust there.
- For backtesting/simulation set `ENABLE_TRADING = False`; signals and orders will only be
  logged, not sent. The EA has the equivalent `LiveTrading` input (default `true`).
- In `PatternBot.mq5`, choose the style with `StrategyMode` (`MODE_SHORT_TERM` is the default
  and reproduces the validated backtest). Keep `UsePreset = true` unless you intentionally
  override individual inputs. `InpFillingMode = 1` (FOK) is required for this broker; IOC
  fails with `[Unsupported filling mode]`.
- Ready-to-load tester presets live in `MQL5/Profiles/Tester/`. The mode/balance matrix is
  `PatternBot_Scalp_Low1k.set`, `PatternBot_Scalp_High10k.set`, `PatternBot_Snipe_Low1k.set`
  and `PatternBot_Snipe_High10k.set`. The scalp pair uses `UsePreset=false` with spread 60
  and trailing/BE off; the snipe pair uses `UsePreset=true` with the validated signal and
  cost filter off. Also kept: `PatternBot_High10k.set` (SHORT_TERM baseline),
  `PatternBot_Low1k.set` and `PatternBot_Low1k_wide_spread.set` (earlier experiments).
  Validated baseline: `PatternBot_Snipe_Low1k.set` (in-sample) plus
  `PatternBot_Snipe_Low1k_OOS.set` / `PatternBot_Snipe_High10k_Clean.set` (OOS, explicit
  `OverrideThresholds=false`). Phase B: `PhaseB_Hybrid_Baseline.set`,
  `PhaseB_Scalp_M5_Only.set`, `PhaseB_Long_Core_Only.set`. Phase C: `PhaseC_Snipe_Guard.set`
  and `PhaseC_Snipe_Guard_Tight.set` (guard ON; each writes its own CSV). **Always click Load
  on the intended preset** — starting without it reuses the auto-saved `PatternBot.set` (see the
  VOID runs). Initial deposit is a Settings-tab value and is **not** stored in a `.set` file.
- With `UsePreset = true`, `ApplyPreset()` hardcodes each mode's effective values; e.g.
  `MODE_SCALP_M30` forces `MaxSpreadPoints = 20`. To override `MaxSpreadPoints`, set
  `UsePreset = false` and copy the mode's values into the individual inputs manually.
- **Manual SL/TP without dropping the preset** (group 2b, default OFF): `OverrideSLTP=true` +
  `ManualSL` / `ManualTP` (price units, `0` = keep the mode value) replaces the core `eff_SL` /
  `eff_TP` (and `effCoreSL` / `effCoreTP`) while keeping SNIPE pending entries, quorum,
  thresholds, cooldown and spread settings. The banner then shows
  `Core ... SL/TP x/y (MANUAL)` plus an `Exits : MANUAL SL ... TP ...` line. Modes 0-3 otherwise
  hard-code their exits in `ApplyPreset()` (`MODE_SNIPE` = 10/30, `MODE_SCALP_M30` = 5/10,
  `MODE_LONG_TERM` = 80/240) so `InpSL`/`InpTP` are ignored while `UsePreset=true`. Scalp modes
  use `InpScalpSL`/`InpScalpTP` (already inputs), HYBRID uses `CoreSL`/`CoreTP`. Any non-default
  SL/TP invalidates the existing equity curves - treat it as a new experiment.
- Optional EA filters: `AvoidSwapAtRollover` (flatten/skip around `RolloverHour`),
  `UseCostFilter` (reject trades that do not cover commission/spread plus a minimum net reward;
  auto = `AutoNetRewardPercent` of account equity, or set `MinNetRewardUSD > 0` to force a fixed USD value),
  `CooldownBars`, `MaxTradesPerDay`, `MaxSpreadPoints`, `TrailingStop`, `BreakEvenAt`,
  `MaxHoldBars`, `UseRiskPercent`/`RiskPercent`/`MaxLot`, and the `SnipeExpiryBars` /
  `SnipeDistancePoints` / `SnipeCancelOnOpposite` pending-order settings.
- Phase C (opt-in, default OFF — see `PHASEC_QUICKSTART.md`): `UseBaselineGuard`,
  `BaseTradesPerDay=2`, `ConvictionBonus=2`, `ConvictionMargin=0.03`, `AllowBestChance`,
  `AllowHedge`, `InpHedgeMagic=123458`, `HedgeTriggerUSD=50`, `HedgeSL=10`, `HedgeTP=20`,
  `HedgeMaxHoldBars=8`, `MaxTotalDrawdownPct=10`, `MaxConsecutiveLosses=3`,
  `MinFreeMarginPct=50`, `DailyProfitTargetPct=3`, `GiveBackGuardPct=50`,
  `LogManualExits`, `RevengeCooldownBars=4`, `DailyHaltCloseAll=false`.
- Group 12 per-timeframe RSI filter (opt-in, default OFF): `UseRsiLevelFilter=false`,
  `RsiLevelLookback=20`, `RsiLevelPeriod=14`, `RsiLevelBand=1.0`, `RsiVetoCount=2`,
  `RsiUseM15..RsiUseD1=true`. Each TF's overbought/oversold level is derived from its own
  20-bar average high/low mapped onto that TF's RSI scale (`MQL5/Include/RsiLevels.mqh`), and
  used as a **core-layer (modes 0-3) entry veto** - SELL blocked when RSI is at/below OS, BUY
  when at/above OB, once `RsiVetoCount` enabled TFs are beyond their level. Off = validated
  baseline; enabling it is a new experiment (existing equity curves invalid). Levels are logged
  as `RSI_LEVELS` rows once per M30 bar and shown in the banner/dashboard.
- Group 13 SWING (only active when `StrategyMode=MODE_SWING`; inert otherwise):
  `EnableSwing=true`, `SwingScanOnly=true`, `SwingSetupTF=PERIOD_M30`, `SwingBiasTF=PERIOD_H1`,
  `SwingUseH4=false`, `SwingMagic=123460`, `SwingLot=0.1`, `SwingMaxTradesDay=2`,
  `SwingCooldownBars=2`, `SwingMaxOpenPositions=1`, `SwingMaxSpreadPoints=30`,
  `SwingEntryExpiryBars=6`, `SwingMaxHoldBars=0`, `SwingSLBufferATR=0.25`,
  `SwingTPMode=SWTP_R_MULTIPLE`, `SwingRMultiple=2.0`, `SwingMinScorePct=70`,
  `SwingMinShapePct=60`, `SwingContextWeight=0.30`, `SwingAllowCounterBias=false`,
  `SwingCounterBiasPatterns=""`, `SwingPatterns="C1,C2,C4,C5,C6,C7,C8,C9,C10,C11,C12,S1,S2"`,
  `SwingUseM15Momentum=false`, `SwingUseVolume=false`, `SwingVolumeSpikeX=1.5`,
  `SwingStructureLimit=true`, `SwingKeyLevelATR=1.0`, `SwingPivotStrength=3`,
  `SwingTrendBars=10`, `SwingAtrPeriod=14`, `SwingScanHorizon=48`,
  `SwingScanBarrierATR=1.0`, `SwingScanMinSignals=30`, `SwingScanSlippagePoints=20`,
  `SwingScanNewsGuardMin=30`, `SwingScanLogVetoed=true`, `SwingServerUTCOffsetHours=0`,
  `SwingDedupeBestOnly=true`. Mode 7 forces core/scalp/SNIPE off in `ApplyPreset()`; the
  70/60 gates are starting values that must be calibrated with `Scripts/SwingScan.mq5`
  before entries are enabled. `MinStopDistancePoints` also floors swing SL/TP distances.

---

## Conventions & Guidance for Agents

- Keep indicator calculations in `Indicators.py` free of MT5/network calls; keep terminal
  interaction in `main.py` and persistence in `Logger.py`.
- Maintain the existing snake_case naming (with the notable class name typo
  `BoulingerBands` — keep it for compatibility) and the inline comment style used throughout.
- Times are epoch seconds from MT5 rate arrays; `start_pos=0` is the running candle,
  `start_pos=1`/`2` skip to closed candles. Take care when changing candle indexing.
- Log every significant state transition with `self.logger.log(...)` using the established
  event names so `transactions.csv` stays parseable.
- Do not commit credentials; they are read from environment variables only.
- Treat `bot.log`, `transactions.csv`, `venv/`, `__pycache__/`, `research/data/`,
  `research/models/` and `research_colab.zip` as generated artifacts.
- **Live trading is ON by default** in both `main.py` (`ENABLE_TRADING = True`) and
  `PatternBot.mq5` (`LiveTrading = true`). The Strategy Tester always simulates orders;
  use a demo account for the live forward test.
- Never edit `MQL5/Include/PatternModel.mqh` by hand — regenerate it via `research.train`.
- Any change to `research/features.py` must be mirrored in `PatternFeatures.mqh`, followed by
  `DumpFeatures.mq5` + `research/parity.py`. Do not trust backtests without a passing parity
  check. The `PF_BbMid()` helper added to `PatternFeatures.mqh` does **not** change any of the
  12 feature outputs, so it does not require a retrain, but both EAs must be recompiled after
  editing that header.
- Strategy-layer changes in `PatternBot.mq5` (modes, presets, swap/cost filters, pending
  sniping orders, position management) do not affect feature parity; recompile the EA and
  re-run `research.parity` only when feature/vote logic changes.
- Record every log review in `changelog.md` (project root): timestamp, source log path,
  run parameters, findings, and any action taken. Append a new section rather than
  overwriting earlier entries. **Every change must also include a Change summary table**
  (what changed / file(s) / result), and the master **Change matrix** at the top of
  `changelog.md` must be updated in the same edit.
- Keep training Colab-friendly: sample caps and shallow trees are intentional; avoid adding
  dependencies that are unavailable on a free CPU runtime.
