"""Side-by-side comparison: PatternBot (no AI model) vs Kaggle-trained AI model.

Both sides are scored on the SAME untouched 135-event temporal holdout used by
the Kaggle run, so every prediction can be laid out next to every other one.

  BASELINE = PatternBot's production Phase D news scorer, a direct Python port
             of CNewsFilter::Polarity()/FundamentalScore() in NewsCalendar.mqh.
             This is the scorer the frozen EA uses when news is enabled.
  AI       = the Kaggle-trained QLoRA adapter's real saved outputs
             (results/lora_self/predictions.json, step 120 / epoch 3).

The EA's own execution rule is applied to both scores:
    f = 0.5 + 0.5 * NewsStrength * score      (NewsStrength = 0.8)
    BUY if f > 0.55, SELL if f < 0.45, else abstain.

This is EVENT-LEVEL RESEARCH. There is no equity curve for the AI path (the
Strategy Tester has no network / LLM); the EA backtest totals are reported
separately in the markdown report.

Run from the project root:
    .\\venv\\Scripts\\python.exe -m comparison.compare_baseline_vs_ai
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from brain.config import NEWS_STRENGTH
from brain.data import Event
from brain.evaluate import auc
from brain.heuristic import event_score
from brain.labels import load_labels

ROOT = Path(__file__).resolve().parent.parent
EVAL_JSONL = ROOT / "brain" / "lora" / "data" / "eval.jsonl"
KAGGLE_PRED = ROOT / "results" / "lora_self" / "predictions.json"
KAGGLE_REPORT = ROOT / "results" / "lora_self" / "eval_report.json"
BRIDGE_DECISIONS = ROOT / "comparison" / "ai_bridge_decisions.jsonl"
OUT_DIR = ROOT / "comparison"

BUY_THRESHOLD = 0.55
SELL_THRESHOLD = 0.45


def _to_event(meta: dict) -> Event:
    return Event(
        int(meta["time"]), meta["currency"], int(meta["impact"]),
        meta["title"], meta["forecast"], meta["prev"], meta["actual"],
    )


def _decision(score: float) -> tuple[str, float]:
    """Return (BUY|SELL|NONE, blended f) using PatternBot's execution rule."""
    f = 0.5 + 0.5 * NEWS_STRENGTH * score
    if f > BUY_THRESHOLD:
        return "BUY", f
    if f < SELL_THRESHOLD:
        return "SELL", f
    return "NONE", f


def _acc(correct: list[int | None]) -> float | None:
    vals = [c for c in correct if c is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def _metrics(rows: list[dict], prefix: str) -> dict:
    out: dict[str, object] = {}
    for hz in ("4h", "24h"):
        dec = [r[f"{prefix}_decision"] for r in rows]
        used = [d for d in dec if d != "NONE"]
        out[f"{hz}_coverage"] = round(len(used) / len(rows), 4)
        out[f"{hz}_n_signals"] = len(used)
        out[f"{hz}_n_buy"] = sum(1 for d in used if d == "BUY")
        out[f"{hz}_n_sell"] = sum(1 for d in used if d == "SELL")
        out[f"{hz}_correct"] = _acc([r[f"{prefix}_correct_{hz}"] for r in rows])
        out[f"{hz}_auc"] = round(
            auc([r[f"{prefix}_score"] for r in rows],
                [r[f"up_{hz}"] for r in rows]) or 0.0, 4
        )
        signed = [r[f"{prefix}_signed_ret_{hz}"] for r in rows]
        out[f"{hz}_sum_signed_ret_pct"] = round(100.0 * sum(signed), 4)
        out[f"{hz}_mean_signed_ret_pct"] = round(100.0 * sum(signed) / len(rows), 4)
    return out


def main() -> int:
    # Same holdout rows and order the Kaggle evaluation used.
    eval_rows = [json.loads(line) for line in EVAL_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    preds = {p["event_key"]: float(p["score"]) for p in json.loads(KAGGLE_PRED.read_text(encoding="utf-8"))}
    labels = {r.event.key: r for r in load_labels()}
    kaggle = json.loads(KAGGLE_REPORT.read_text(encoding="utf-8"))

    # The AI column comes from the Phase E bridge's real decision output when
    # available (generate with: python -m brain.bridge.decision_service --events).
    bridge = {}
    if BRIDGE_DECISIONS.exists():
        for line in BRIDGE_DECISIONS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                bridge[rec["event_key"]] = rec
    bridge_matches = sum(
        1 for k, d in bridge.items()
        if abs(float(d["fundamental_score"]) - preds[k]) < 1e-9
    )

    rows: list[dict] = []
    for item in eval_rows:
        meta = item["meta"]
        key = meta["event_key"]
        if key not in preds:
            raise SystemExit(f"Kaggle prediction missing for {key}")
        if key not in labels:
            raise SystemExit(f"label missing for {key}")
        lab = labels[key]
        evt = _to_event(meta)

        pb_score = event_score(evt)[0]
        ai_score = float(bridge[key]["fundamental_score"]) if key in bridge else preds[key]
        pb_dec, pb_f = _decision(pb_score)
        ai_dec, ai_f = _decision(ai_score)

        row: dict = {
            "event_key": key,
            "time_epoch": meta["time"],
            "time_utc": datetime.fromtimestamp(
                int(meta["time"]), timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "currency": meta["currency"],
            "impact": meta["impact"],
            "title": meta["title"],
            "forecast": meta["forecast"],
            "prev": meta["prev"],
            "actual": meta["actual"],
            "entry_time_epoch": lab.entry_time,
            "entry_close": lab.entry_close,
        }
        for hz in ("4h", "24h"):
            up = lab.ups[hz]
            ret = lab.returns[hz]
            row[f"ret_{hz}_pct"] = round(100.0 * ret, 4)
            row[f"up_{hz}"] = up
            for tag, dec in (("pb", pb_dec), ("ai", ai_dec)):
                correct = None if dec == "NONE" else int((dec == "BUY") == (up == 1))
                row[f"{tag}_correct_{hz}"] = correct
                row[f"{tag}_signed_ret_{hz}"] = (
                    0.0 if dec == "NONE" else (ret if dec == "BUY" else -ret)
                )
        row.update({
            "pb_score": round(pb_score, 6), "pb_f": round(pb_f, 6), "pb_decision": pb_dec,
            "ai_score": round(ai_score, 6), "ai_f": round(ai_f, 6), "ai_decision": ai_dec,
            "same_direction": int(pb_dec == ai_dec),
        })
        rows.append(row)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys())
    with (OUT_DIR / "all_predictions.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    pb = _metrics(rows, "pb")
    ai = _metrics(rows, "ai")
    agree = sum(r["same_direction"] for r in rows)
    summary = {
        "kind": "event-level comparison (no AI equity curve; demo forward only)",
        "holdout_events": len(rows),
        "holdout_source": str(EVAL_JSONL.relative_to(ROOT)),
        "ai_model": kaggle["base"],
        "ai_checkpoint": kaggle["checkpoint_status"],
        "ai_distinct_scores": sorted({r["ai_score"] for r in rows}),
        "bridge_decisions_used": len(bridge),
        "bridge_scores_matching_kaggle": bridge_matches,
        "decision_rule": {
            "f": f"0.5 + 0.5*{NEWS_STRENGTH}*score",
            "buy_if_f_above": BUY_THRESHOLD,
            "sell_if_f_below": SELL_THRESHOLD,
        },
        "baseline_PatternBot_heuristic": pb,
        "ai_Kaggle_LoRA": ai,
        "same_direction_decisions": agree,
        "different_direction_decisions": len(rows) - agree,
        "kaggle_report_metrics": kaggle["results"],
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"events: {len(rows)}")
    print(f"agreement: {agree}/{len(rows)}")
    print("BASELINE (PatternBot heuristic):", json.dumps(pb))
    print("AI (Kaggle LoRA):              ", json.dumps(ai))
    print(f"\nCSV  -> {OUT_DIR / 'all_predictions.csv'}")
    print(f"JSON -> {OUT_DIR / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
