# Phase D — Fundamental News Scoring + Blackout: operator guide

Phase D adds an **opt-in** fundamental layer on top of the frozen ML signal. It does **not**
retrain, re-export or promote any model. The baseline `52cb3372828cca11` remains the only
validated model. With `UseNewsFilter=false` (the default) the EA is behaviourally identical to
the validated Phase B/C EA.

## What it does

| Feature | Default | Effect |
|---|---|---|
| `UseNewsFilter` | `false` | Master switch. OFF = no news logic at all, zero change to votes or entries. |
| `NewsCurrencies` | blank | Blank = derive from symbol: XAUUSD → `USD`, EURUSD → `EUR,USD`. |
| `NewsMinImpact` | 2 | 2 = HIGH only (NFP, CPI, FOMC, …). 1 = HIGH + MODERATE. |
| `NewsBeforeMinutes` / `NewsAfterMinutes` | 30 / 15 | No new entries from 30 min before to 15 min after an event; pending limits are deleted. |
| `NewsCancelPending` | `true` | Cancel core (123456) and scalp (123457) pending orders in the blackout. |
| `FundamentalWeight` | 1.5 | Fundamental : technical vote weight in normal conditions (1.5 : 1). |
| `FundamentalWeightHigh` | 2.0 | Fundamental weight when a HIGH-impact event is within `NewsWeightHours` (2 : 1). |
| `TechnicalWeight` | 1.0 | Technical weight — deliberately kept at 1. |
| `NewsWeightHours` | 4 | Proximity window for the 2 : 1 switch (also applies to forecast-based scores). |
| `NewsLookbackHours` | 12 | How far back released surprises contribute to the score. |
| `NewsStrength` | 0.8 | Caps the fundamental probability at 0.5 ± 0.4. |
| `NewsLogEveryScore` | `true` | Emit a `NEWS_SCORE` CSV row for every blended vote. |

**How the vote blend works.** Each timeframe still computes the same 12-feature technical
probability `P(up)`. Phase D blends it with a fundamental probability `F`:

```
P_blended = (Wf * F + Wt * P_tech) / (Wf + Wt)
Wf = 1.5 (normal) or 2.0 (HIGH impact near),  Wt = 1.0
```

The blended value is what the existing 0.55 / 0.45 thresholds and quorum see. If there is **no
usable news event** (empty CSV, no releases, no forecasts), `F` is undefined and the technical
probability passes through unchanged — Phase D can never stop the bot from trading just because
the calendar file is missing.

**No look-ahead.** For past events only released actuals are used. For upcoming events the score
uses *forecast vs previous* only, never the actual stored in the CSV. The event schedule is public
information, so the 2 : 1 weight switch is legitimate; the outcome is not.

**Direction mapping.** For XAUUSD, stronger-than-expected US data normally pushes gold down
(polarity −1); unemployment / jobless claims / deficit / budget / trade-balance data push gold up
(+1). For a symbol whose base is a currency (e.g. EURUSD) the polarity is inverted for base-currency
events. This is a heuristic, not a learned model — treat Phase D results as experimental.

## Step 1 — export the calendar (mandatory, once per test window)

The MQL5 calendar API **does not work in the Strategy Tester**. It must be read on a connected
chart and written to a CSV snapshot:

1. Make sure MT5 is connected to the demo server and the Economic Calendar has data.
2. In MetaEditor compile `MQL5/Scripts/NewsCalendarExport.mq5` (0 errors / 0 warnings verified
   2026-11-19) and drag it onto any XAUUSD chart.
3. Inputs: `StartDate=2026.01.01`, `EndDate=2026.12.31`, `Currencies=USD`,
   `OutFile=NewsCalendar.csv`.
4. Check the Experts/Journal tab for `NEWS EXPORT DONE: N events -> ...`. `N` must be > 0.
5. The file appears at `Terminal\Common\Files\NewsCalendar.csv` — this is a shared location, so
   the Strategy Tester agent can read the same file.

CSV columns (header included): `time_epoch,currency,impact,title,forecast,prev,actual`.
Impact: `0` low / `1` moderate / `2` high. Missing values are `NA`. Time is broker-server epoch
seconds (the MQL5 calendar already returns trade-server time — do not apply a GMT offset).

> **Loader fixed 2026-11-19.** The first three runs reported `events 0` because `LoadCsv()` read
> only one field of the 7-field header, shifting every data row until `StringToInteger("USD")`
> returned 0. `NewsCalendar.mqh` now skips to the first epoch token and reads exactly 7 fields per
> row. It tries Common/local × Unicode/ANSI and prints a diagnostic to the tester log, e.g.
> `NEWS CSV LOAD: NewsCalendar.csv rows=3714 source=COMMON/UNICODE`. **Require `rows > 0` in the
> banner/log before trusting a news run** — `events 0` means the filter was inactive and the run
> is a plain baseline regression, not a Phase D test.

## Step 2 — presets

| Preset | Purpose |
|---|---|
| `PhaseD_News_Only.set` | Validated SNIPE baseline + news only. Guard **OFF**, core ON, scalp OFF. CSV `PatternBot_News.csv`. |
| `PhaseD_News_Guard.set` | News + Phase C guard both ON, **core ON / scalp OFF**. CSV `PatternBot_NewsGuard.csv`. Compare against News_Only to isolate the guard. |
| `PatternBot_Snipe_GuardOFF_Regression.set` | **Guard OFF and news OFF** — must still reproduce the validated baseline. |

All three list every input explicitly (98/98) with clean line endings. Deposit and date range
are Settings-tab values and are never stored in a `.set`.

## Step 3 — verification checklist (manual, in MT5)

1. Recompile `PatternBot.mq5` (0 errors / 0 warnings verified 2026-11-19), then **reselect the
   Expert** (another EA → PatternBot) or restart MT5. The tester caches the old `.ex5`.
2. Strategy Tester → XAUUSD, M30. Always **click Load** on the intended preset.
3. Settings tab: **Modeling = "Every tick"** (generated ticks). `TicksMode=4` ("real ticks")
   silently clamps the window to 2026-11-18 on this broker. Set From `2026-08-01`, To
   `2026-11-18`, deposit **$1,000**.
4. Verify the banner before trusting any run:
   - `Mode : SNIPE`, `Snipe limit : ON`, `Core : ON`, `Scalp : OFF`
   - `Thresholds : BUY > 0.55  SELL < 0.45` with **no `(OVERRIDE)`**
   - `News : ON  events >0  source CSV  curr USD` — and in the tester log
      `NEWS CSV LOAD: NewsCalendar.csv rows=3714 source=COMMON/UNICODE`
   - `News score : fundamental 1.50 : technical 1.00   high-impact 2.00 : 1.00`
   - `BaselineGuard: OFF` (for `PhaseD_News_Only.set`)
   - hash `52cb3372828cca11`
5. **Regression first:** run `PatternBot_Snipe_GuardOFF_Regression.set` and require exactly
   **1,831.42 USD** (100 SELL decisions, 15 trades) before any news run is considered valid.
6. News run: inspect `PatternBot_News.csv` for `NEWS_SCORE` (check `f`, `blended`, `fw`, `HIGH`),
   `NEWS_BLACKOUT_START` / `NEWS_BLACKOUT_END`, `PENDING_REMOVED ... news_blackout`, and
   `NEWS_BLOCK` rows. No `NEWS_*` rows means the CSV was not loaded or no event was in range.
7. **No live deployment.** Demo forward test only after backtests are understood.

## Known limitations

- The signal remains short-only in validated windows (446/447 in-sample, 100/100 OOS). Phase D
  does not change that and is not a fix for it.
- The fundamental polarity is a hand-written heuristic; it has not been trained or validated.
  All three ML models are near-random predictors. Phase D is a **candidate layer**, not a
  promoted improvement.
- High-impact weeks can produce many blackout windows, so the news preset may trade less than the
  baseline. That is the intended risk behavior, not a bug.
- The tester reads a static CSV. A live chart can rebuild events from the calendar API when the
  CSV is absent (refreshed once per minute), but that path is untested on this demo account.
