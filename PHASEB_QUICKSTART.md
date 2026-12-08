# Phase B quick start — PatternBot v2.00

Phase B adds **user-selectable core + scalp strategies** to the EA. Modes 0–3 are the
unchanged, validated baseline; modes 4–6 are new. Nothing in this phase modifies the
frozen baseline model or the Python `main.py` bot.

## The three models

| Include file | Role | Hash | Function | Status |
|---|---|---|---|---|
| `PatternModel.mqh` | baseline short edge, core layer | `52cb3372828cca11` | `PatternPredict()` | **FROZEN / validated** |
| `PatternModelLong.mqh` | dedicated long core | `baa9861555a900ee` | `PatternPredictLong()` | candidate — parity pending |
| `PatternModelScalp.mqh` | M5 scalp, both directions | `37decbc533ee0bb3` | `PatternPredictScalp()` | candidate — provisional |

Rollback copy: `PatternModel-old.mqh` is byte-identical to the frozen baseline.
Each header uses unique symbols (`PM_` / `PML_` / `PMS_`), so all three compile into one EA.

## Modes

| # | Mode | Layers | Entries | Exits |
|---|---|---|---|---|
| 0 | `SCALP_M30` | core | baseline SELL | SL 5 / TP 10, tight frequency filters |
| 1 | `SNIPE` | core | baseline SELL | pending SELL LIMIT at BB mid, SL 10 / TP 30 |
| 2 | `SHORT_TERM` | core | baseline SELL | SL 10 / TP 30 (exact validated config) |
| 3 | `LONG_TERM` | core | baseline SELL | SL 80 / TP 240, trailing 40 |
| 4 | `SCALP_M5` | scalp only | M5 model, BUY or SELL | SL 5 / TP 10, pending at BB mid, max hold 6 M5 bars |
| 5 | `SNIPE_BI` | scalp only | M5 model, BUY or SELL | same as 4 (kept as a distinct selector for experiments) |
| 6 | `HYBRID` | core **and** scalp | core short (baseline) + core long (long model) + scalp (M5 model) | core wide, scalp tight |

Two extra selectors work across modes:

- **Direction** — `BOTH` / `LONG_ONLY` / `SHORT_ONLY`. A baseline-only mode set to
  `LONG_ONLY` will warn at startup because the frozen model is short-biased.
- **Term** — `SHORT` / `LONG`. Modes 0–3 hardcode their exits and warn if changed;
  in the new modes it is informational (core = long term, scalp = short term).

## Input groups (in the EA dialog)

1. **Quick start** — `StrategyMode`, `Direction`, `Term`, `UsePreset`. With
   `UsePreset=true` (recommended) you only touch these four.
2. **Risk & safety** — live/simulation, symbol, lot, `MaxTotalLots` (combined core+scalp
   cap, 0 = unlimited), `MaxDailyLossPct` (daily equity halt), slippage, filling mode
   (`1` = FOK, required by this broker).
3. **Core layer** — master switch, short/long switches, magic, legacy SL/TP, HYBRID
   wide SL/TP/trailing/max-hold, deep-pullback filter and long-vote threshold.
4. **Scalp layer** — master switch, separate magic `123457`, lot/SL/TP, pending expiry,
   max hold, cooldown, max positions, spread filter, BUY/SELL vote thresholds.
5. **Model votes** — `BuyThreshold` / `SellThreshold`, `OverrideThresholds`, `Quorum`,
   `FreshnessX`, `RequireFastTF`.
6. **Frequency / exits** — cooldown, max trades/day, spread, trailing, break-even, max hold,
   risk-based sizing.
7. **Swap / cost** — rollover guard and net-reward filter.
8. **Sniping** — core pending lifetime/distance/opposite-cancel.
9. **Display / logging** — on-chart dashboard and CSV options.

`OnInit` prints an **effective-settings banner** (mode, direction, both model hashes, all
effective exits, layer states, guards) and a list of **warnings** for stub models, unlimited
exposure, ignored `Term`, and short-only bias. Check this banner before every tester run.

## Ready presets

In `MQL5/Profiles/Tester/`:

| Preset | Purpose |
|---|---|
| `PhaseB_Hybrid_Baseline.set` | both layers at once; core wide exits + scalp pending |
| `PhaseB_Scalp_M5_Only.set` | M5 scalp alone; core disabled |
| `PhaseB_Long_Core_Only.set` | long core alone; scalp disabled, `LONG_ONLY`, lower long cutoff |

Legacy baseline presets are untouched; use `PatternBot_Snipe_High10k_Clean.set` for the
validated $10k SNIPE check (banner must show `Mode : SNIPE`, `Snipe limit : ON`,
`0.55 / 0.45`, **no `(OVERRIDE)`**, hash `52cb3372828cca11`).

The deposit is a **Settings-tab value** and is never stored in a `.set` file.

## Process to test a preset

1. Recompiled EA? **Re-select the Expert** in the tester (pick another EA, then PatternBot)
   or restart MT5 — otherwise the tester silently uses the cached old `.ex5`.
2. In the tester, click **Load** and pick the intended `.set`. Do not just press Start:
   MT5 auto-saves the last inputs to `PatternBot.set` and reuses them.
3. Set the deposit on the Settings tab.
4. Start the run, then verify the banner: mode, direction, core/scalp states, and all three
   hashes. Any `(OVERRIDE)` or unexpected hash means stop and fix the inputs.
5. Signals, votes, decisions and orders are written to the tester's `MQL5/Files/` folder. Each
   Phase B preset uses its own log so runs cannot overwrite each other and a chart EA holding
   the default `PatternBot.csv` cannot block the tester:
   `PatternBot_Hybrid.csv` / `PatternBot_Long.csv` / `PatternBot_Scalp.csv`.
   The final column `q` is the layer (`CORE`, `CORE_SHORT`, `CORE_LONG`, `SCALP`).
   If a run dies at OnInit with `Cannot open log file ... error 5004`, **first check the preset's
   line endings**: a `.set` with `\r\r\n` (CR CR LF) appends a stray `\r` to every input value,
   including `LogFileName`, which becomes an invalid Windows filename. All Phase B presets were
   fixed to clean LF on 2026-11-19. Verify with
   `[regex]::Matches([IO.File]::ReadAllText($f), "\`r\`r\`n").Count` → must be **0**. If the
   endings are clean but the file is still locked (an EA on a chart may hold `PatternBot.csv`),
   remove PatternBot from all charts and restart MT5 (or stop the tester agent) before retrying.

## Promotion gate — parity DONE, backtests still required

The candidate long/scalp models are exported and their array-vs-sklearn check passed
(`export verification ... = 1e-16`). All three parity gates **PASS** on real MT5 dumps:

- ~~In MT5, drag `DumpFeaturesLong.mq5` and `DumpFeaturesScalp.mq5` onto XAUUSD charts.~~ **DONE**
  (they wrote `features_dump_long.csv` / `features_dump_scalp.csv` and placed no trades).
- ~~Locally run both parity gates:~~ **DONE** — baseline 480 rows, long 480, scalp 120 provisional:
  ```
  .\venv\Scripts\python.exe -m research.parity         # 480 rows, PASS
  .\venv\Scripts\python.exe -m research.parity_long    # 480 rows, PASS
  .\venv\Scripts\python.exe -m research.parity_scalp   # 120 rows, PASS (provisional)
  ```
  If scalp parity ever shows large feature diffs with 0 vote mismatches, refresh the M5 cache
  (`python -m research.data --download --only M5 --years 1`); a forming bar in the cache is the
  usual cause. `research.data` now drops that bar automatically.

Still required before promotion:

1. Backtest each new mode and compare against the frozen baseline.
2. Demo forward-test before any live use. **No live deployment yet.**

## Known limitations (do not misread as bugs)

- **Short bias is real.** The frozen baseline emitted 446 SELL / 1 BUY in-sample and 100/100
  SELL out-of-sample. Threshold tuning is exhausted — do not "fix" it with BUY thresholds.
- **Long model is weak.** Holdout AUC ≈ 0.505 (near random) and BUY votes at the 0.55 cutoff
  are ~7.7% (M30), 6.0% (H1), 2.9% (D1). With W1 casting no votes in the tester, quorum 3
  means M30+H1+D1 unanimity, so long entries are rare. `PhaseB_Long_Core_Only.set` lowers
  the cutoff to 0.52 and disables the pullback filter purely to exercise the code path —
  it does **not** claim an edge.
- **Scalp is provisional.** M5 bars go back ~6 months, but the broker's real-tick history
  only starts 2026-11-18. Generated-tick results are not validation. Also, the scalp model
  is short-biased at 0.55/0.45 (812 SELL vs 17 BUY votes on the holdout).
- **W1 casts no votes in the tester** (~313 weekly bars < `PF_BARS` 240 is fine locally, but
  the tester's cached history is shorter), so quorum 3 effectively means M30/H1/D1.
- Hedge account required for simultaneous opposite core/scalp positions. FOK filling only.

## Rollback

Copy `PatternModel-old.mqh` over `PatternModel.mqh` if the baseline hash ever drifts from
`52cb3372828cca11`; recompile both EAs. The new long/scalp headers can be re-generated with
`python -m research.train_long` / `train_scalp`, or re-stubbed with
`python -m research.export_mql5 --stub --model phase_b` (which never touches the baseline).
