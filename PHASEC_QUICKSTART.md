# Phase C — Baseline Guard (anti-greed layer): operator guide

Phase C is **risk/discipline only**. It does not train, change or promote any model.
The frozen baseline `52cb3372828cca11` and all Phase B results are untouched.

## What it does

| Feature | Default | Effect |
|---|---|---|
| `UseBaselineGuard` | `false` | Master switch. **OFF = byte-for-byte legacy behavior.** |
| `BaseTradesPerDay` | 2 | Max entries/day across core + scalp + hedge (pending orders count) |
| `ConvictionBonus` | 2 | Extra slots on a high-conviction signal (1 best chance + 1 hedge) |
| `ConvictionMargin` | 0.03 | M30/H1/D1 must all vote the same way with p<=0.42 (SELL) or p>=0.58 (BUY) |
| `AllowBestChance` | true | One same-direction re-entry, once/day, using a bonus slot |
| `AllowHedge` | true | One opposite hedge, once/day, using the other bonus slot |
| `HedgeTriggerUSD` | 50 | Hedge only when a real position floats at least this much loss |
| `HedgeSL` / `HedgeTP` | 10 / 20 | Fixed hedge exits |
| `HedgeMaxHoldBars` | 8 | Hard time exit in M30 bars |
| `InpHedgeMagic` | 123458 | Must differ from core (123456) and scalp (123457) |
| `MaxTotalDrawdownPct` | 10 | Peak-equity drawdown kill switch |
| `MaxConsecutiveLosses` | 3 | Halt for the day after N losers |
| `MinFreeMarginPct` | 50 | Block entries below this free-margin/equity % |
| `DailyProfitTargetPct` | 3 | Stop entries after this daily gain |
| `GiveBackGuardPct` | 50 | Halt if half the daily peak profit is given back |
| `RevengeCooldownBars` | 4 | No new entries for N M30 bars after a manual exit |
| `DailyHaltCloseAll` | false | Also flatten open positions when a halt triggers |

**Broker constraint:** XAUUSD min lot = **0.1**, step **0.1** (no smaller gold symbol on this
account). A true equity-scaled sub-0.1 ladder is impossible here. The account is
**HEDGED mode (2)**, so the opposite order with magic 123458 is a genuine hedge.

## Presets

- `MQL5/Profiles/Tester/PhaseC_Snipe_Guard.set` — main guard preset. Own CSV
  `PatternBot_PhaseC.csv`. Verify banner shows `BaselineGuard: ON  entries/day 2  conviction
  bonus 2  best=ON hedge=ON`.
- `MQL5/Profiles/Tester/PhaseC_Snipe_Guard_Tight.set` — **test only**. Base 1 / bonus 1, best
  chance off, hedge trigger $5, DD 1%, 1 consecutive loss, target 0.5%, give-back 10%,
  `DailyHaltCloseAll=true`. Own CSV `PatternBot_PhaseC_Test.csv`. Designed to force guard rows
  in a short backtest; do not treat its P&L as a strategy result.

Both files list every input explicitly and use clean LF endings (the CRCRLF bug caused tester
error 5004 in Phase B). Deposit is a Settings-tab value, never stored in the `.set`.

## Verification checklist (manual, in MT5)

1. In MetaEditor, confirm `PatternBot.mq5` compiles: 0 errors / 0 warnings (verified 2026-11-19).
2. In MT5, **reselect the Expert** (pick another EA, then PatternBot) or restart the terminal —
   otherwise the tester keeps the cached old `.ex5` and silently drops new inputs.
3. Strategy Tester: XAUUSD, M30. Always **click Load** on the intended preset; never rely on the
   tester auto-saved `PatternBot.set`. Set the deposit on the Settings tab.
4. Verify the banner before trusting any run:
   - `Mode : SNIPE`, `Snipe limit : ON`
   - `Thresholds : BUY > 0.55  SELL < 0.45` with **no `(OVERRIDE)`**
   - hashes: `52cb3372828cca11` / `baa9861555a900ee` / `37decbc533ee0bb3`
   - `BaselineGuard: ON` (for the guard presets)
5. Run these three tests:
   - **Regression:** load the existing `PatternBot_Snipe_Low1k_OOS.set` (guard OFF). Expect the
     validated **1,831.42 USD (+83.14%)** over 2026-08-01 → 11-18 on $1,000. Any change means
     the guard-off path was broken — stop and investigate.
   - **Guard ON:** `PhaseC_Snipe_Guard.set`, same window/deposit. Check `PatternBot_PhaseC.csv`
     for `NEW_DAY`, `HIGH_CONVICTION`, `BEST_CHANCE`, `HEDGE_TRIGGER`, `RISK_HALT`, `TARGET_HIT`
     and `SKIPPED,entry_cap`. Entry attempts must never exceed the daily budget.
   - **Tight test:** `PhaseC_Snipe_Guard_Tight.set`, short window. Confirm kill switches fire and
     log (this preset is expected to halt early — that is a PASS, not a P&L result).
6. Demo forward test only: attach PatternBot to XAUUSD M30, `StrategyMode=1`, `UsePreset=true`,
   guard preset loaded, `LiveTrading=true`, FOK. **Never forward-test on a live account.**

## CSV events added

`NEW_DAY`, `HIGH_CONVICTION`, `BEST_CHANCE`, `HEDGE_TRIGGER`, `DEAL_OUT`, `MANUAL_EXIT`,
`RISK_HALT`, `TARGET_HIT`, and `SKIPPED` reasons `entry_cap`, `guard_halt`, `low_free_margin`,
`revenge_cooldown`. Tester CSVs are UTF-16; the `Layer` value is at column index 18.

## Known limitations / assumptions

- "High probability" and "hedge" were not explicitly defined by the user; the operating
  definitions above are conservative assumptions and can be changed via inputs.
- Stopping early on a Manual Exit is **logged and braked** (revenge cooldown) — the EA cannot
  physically prevent the user from closing a trade manually.
- No scale-out/partial TP was added: the fixed TP 30 from the validated baseline is preserved.
- Best chance is implemented for legacy modes 0–3 (the validated SNIPE profile). HYBRID core
  keeps its own wide exits and does not use the best-chance slot; hedging works in all modes.
