"""Render the full side-by-side comparison report from the generated CSV/JSON."""
from __future__ import annotations

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader((HERE / "all_predictions.csv").open(encoding="utf-8")))
s = json.loads((HERE / "summary.json").read_text(encoding="utf-8"))
pb, ai = s["baseline_PatternBot_heuristic"], s["ai_Kaggle_LoRA"]

L: list[str] = []
a = L.append
a("# PatternBot vs Kaggle-trained AI model - full prediction and result comparison")
a("")
a("Generated 2026-11-27 from the **same 135-event untouched temporal holdout** used by the")
a("Kaggle run. Every prediction is shown below. Event-level research only: the AI path has")
a("**no Strategy Tester equity curve** (the tester has no network/LLM), so it is demo-forward-only.")
a("")
a("## 0. What was actually tested")
a("")
a("| Side | Scorer | Where it runs | Equity curve? |")
a("|---|---|---|---|")
a("| **A - PatternBot (no AI model)** | frozen GBM `52cb3372828cca11` for votes + deterministic news heuristic (port of `NewsCalendar.mqh`) | inside `PatternBot.mq5` | **Yes** - validated backtest |")
a("| **B - AI bridge + trained model** | Kaggle QLoRA `Qwen/Qwen2.5-1.5B-Instruct`, step 120, via `PhaseEBridge.mq5` + `brain/bridge/` | external service, score only | **No** - demo forward only |")
a("")
a("Both event-level scorers are pushed through the EA's own decision rule:")
a("")
a("```")
a("f = 0.5 + 0.5 * 0.8 * score      # NewsStrength = 0.8")
a("BUY if f > 0.55 ; SELL if f < 0.45 ; otherwise abstain")
a("```")
a("")
a("---")
a("")
a("## 1. Side A - PatternBot (no AI model) - result")
a("")
a("Validated EA backtests already on record (deterministic path, frozen model, no news/AI):")
a("")
a("| Window | Deposit | Final balance | Return | Decisions | Trades |")
a("|---|---:|---:|---:|---:|---:|")
a("| In-sample 2026-01-01 -> 08-01 | $1,000 | **$4,189.76** | +318.98% | 447 (446 SELL / 1 BUY) | 65 |")
a("| Out-of-sample 2026-08-01 -> 11-18 | $1,000 | **$1,831.42** | +83.14% | 100 (all SELL) | 15 |")
a("")
a("On the 135-event holdout, PatternBot's deterministic scorer produced:")
a("")
a(f"- 4h: **{pb['4h_correct']:.2%} accuracy**, **AUC {pb['4h_auc']}**, "
  f"{pb['4h_n_signals']} signals ({pb['4h_n_buy']} BUY / {pb['4h_n_sell']} SELL), "
  f"coverage {pb['4h_coverage']:.2%}.")
a(f"- 24h: **{pb['24h_correct']:.2%} accuracy**, **AUC {pb['24h_auc']}**, "
  f"same {pb['24h_n_signals']} signals, sum of signed forward return "
  f"{pb['24h_sum_signed_ret_pct']:+.2f}%.")
a("")
a("---")
a("")
a("## 2. Side B - AI bridge + Kaggle-trained model - result")
a("")
a("The bridge was built and connected in this session:")
a("")
a("| Component | File | Status |")
a("|---|---|---|")
a("| Thin EA (writes snapshot, validates decision, executes limits) | `MQL5/Experts/PhaseEBridge.mq5` / `.ex5` | **compile PASS - 0 errors / 0 warnings** |")
a("| Decision service (EA snapshot -> score-only decision) | `brain/bridge/decision_service.py` | **selftest PASS** |")
a("| Local/VPS forwarder (file <-> HTTP, fail-closed) | `brain/bridge/forwarder.py` | **round-trip PASS** |")
a("| Model outputs consumed | `results/lora_self/predictions.json` (adapter SHA256 `3B88BE93...6DC42E`) | 135/135 decisions match |")
a("")
a("Result on the same holdout:")
a("")
a(f"- **All 135 AI scores are `-1.0`** - the adapter collapsed to a constant. "
  f"{s['bridge_decisions_used']} bridge decisions were emitted, all `SELL`, "
  f"confidence 1.0.")
a(f"- 4h: {ai['4h_correct']:.2%} accuracy, **AUC {ai['4h_auc']}**.")
a(f"- 24h: {ai['24h_correct']:.2%} accuracy, **AUC {ai['24h_auc']}**.")
a(f"- Directional agreement with PatternBot: **{s['same_direction_decisions']}/135** "
  f"({s['same_direction_decisions']/135:.1%}); "
  f"{s['different_direction_decisions']} conflicts.")
a("")
a("Independent re-evaluation on this machine (loading the extracted adapter itself, not just")
a("the Kaggle JSON) reproduced it exactly: 135 events, 0 parse errors, LoRA mean score")
a("`up = -1.0` and `down = -1.0`, AUC 0.5 / 0.5; heuristic 0.5751 / 0.5063.")
a("See `brain/lora/self/kaggle/eval_report_ours.json`.")
a("")
a("> **Important:** the AI's positive `sum_signed_ret` "
  f"({ai['24h_sum_signed_ret_pct']:+.2f}% at 24h) is NOT skill. It is an always-SELL "
  "bias meeting a holdout in which gold fell more often than it rose. AUC 0.500 means "
  "the score carries **zero** ranking information; a constant score would produce the "
  "same result. Accuracy 0.5259 is just the majority-class (down) rate.")
a("")
a("---")
a("")
a("## 3. Head-to-head metrics")
a("")
a("| Metric (135 events) | PatternBot heuristic | Kaggle LoRA via bridge | Winner |")
a("|---|---:|---:|---|")
for hz in ("4h", "24h"):
    a(f"| {hz} AUC | **{pb[hz+'_auc']}** | {ai[hz+'_auc']} | PatternBot |")
    a(f"| {hz} accuracy (on signals) | **{pb[hz+'_correct']:.2%}** ({pb[hz+'_n_signals']} signals) | "
      f"{ai[hz+'_correct']:.2%} ({ai[hz+'_n_signals']} signals) | PatternBot |")
    a(f"| {hz} BUY / SELL signals | {pb[hz+'_n_buy']} / {pb[hz+'_n_sell']} | "
      f"{ai[hz+'_n_buy']} / {ai[hz+'_n_sell']} | - |")
    a(f"| {hz} coverage | {pb[hz+'_coverage']:.2%} | **{ai[hz+'_coverage']:.2%}** | AI (but constant) |")
a("")
a("---")
a("")
a("## 4. All 135 predictions, side by side")
a("")
a("`PB` = PatternBot heuristic, `AI` = Kaggle LoRA through the bridge.")
a("`4h↑`/`24h↑` = 1 when gold rose over that horizon. `OK` = correct, `X` = wrong, `-` = abstain.")
a("")
a("| # | Event (UTC) | Title | 4h↑ | PB score | PB | PB 4h | AI score | AI | AI 4h | Same | 24h↑ | PB 24h | AI 24h |")
a("|---:|---|---|---:|---:|---|---|---:|---|---|---|---|---|")
for i, r in enumerate(rows, 1):
    def mark(tag, hz):
        v = r[f"{tag}_correct_{hz}"]
        return "-" if v == "" else ("OK" if v == "1" else "X")
    a(f"| {i} | {r['time_utc']} | {r['title'].replace('|','/')} | {r['up_4h']} | "
      f"{float(r['pb_score']):+.2f} | {r['pb_decision']} | {mark('pb','4h')} | "
      f"{float(r['ai_score']):+.2f} | {r['ai_decision']} | {mark('ai','4h')} | "
      f"{'Y' if r['same_direction']=='1' else 'N'} | {r['up_24h']} | "
      f"{mark('pb','24h')} | {mark('ai','24h')} |")
a("")
a("The machine-readable version with all fields (forecast/prev/actual, entry price,")
a("forward returns, blended `f`, signed returns) is `comparison/all_predictions.csv`.")
a("")
a("---")
a("")
a("## 5. Verdict")
a("")
a("1. **The trained Kaggle model is not usable.** It emits a single constant `-1.0` for all 135 events; AUC is exactly 0.500 on both horizons. It cannot rank outcomes and cannot be promoted.")
a("2. **PatternBot's deterministic scorer wins** on ranking (AUC 0.5751 vs 0.5000 at 4h) and on accuracy (57.66% vs 50.37%).")
a("3. **The bridge works** - the EA contract, decision service, forwarder and fail-closed behaviour are implemented and compile/round-trip clean - but it is connected to a model with no signal.")
a("4. **No live deployment.** The AI path remains demo-forward-only, and the validated PatternBot preset is unchanged.")
a("")
a("### Reproduce")
a("")
a("```")
a(".\\venv\\Scripts\\python.exe -m brain.bridge.decision_service --selftest")
a(".\\venv\\Scripts\\python.exe -m brain.bridge.decision_service --events")
a(".\\venv\\Scripts\\python.exe -m comparison.compare_baseline_vs_ai")
a(".\\venv\\Scripts\\python.exe -m comparison.write_report")
a("```")
a("")

(HERE / "COMPARISON_REPORT.md").write_text("\n".join(L), encoding="utf-8")
print(f"wrote {HERE / 'COMPARISON_REPORT.md'} ({len(L)} lines)")
