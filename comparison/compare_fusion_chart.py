"""Fusion replay using REAL frozen-model chart probabilities at each event.

This replaces the proxy used by comparison.compare_fusion with the actual
P(up) produced by PatternModel.mqh (hash 52cb3372828cca11) on the last closed
M30/H1/D1 bar strictly before each event. Features are computed by the same
research.features code that passed research/parity.py against the MQL5 EA.

EVENT-LEVEL RESEARCH ONLY. No EA backtest, no equity curve, no promotion.

Run with the light venv:

    .\\venv\\Scripts\\python.exe -m comparison.compare_fusion_chart
"""
from __future__ import annotations

import bisect
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brain.evaluate import metrics  # noqa: E402
from brain.fusion import action_hint, fuse, tech_score_from_probabilities  # noqa: E402
from research import config as C  # noqa: E402
from research.features import compute_features  # noqa: E402
from research.mqh_model import load_model, predict  # noqa: E402

PRED_CSV = ROOT / "comparison" / "news_only_predictions.csv"
OUT_CSV = ROOT / "comparison" / "fusion_chart_predictions.csv"
SUMMARY_JSON = ROOT / "comparison" / "fusion_chart_summary.json"
REPORT_MD = ROOT / "comparison" / "FUSION_CHART_REPORT.md"
CHART_TFS = ("M30", "H1", "D1")


def bias_of(score: float) -> str:
    return "bullish" if score > 0.05 else "bearish" if score < -0.05 else "neutral"


def agreement(a: float, b: float) -> bool:
    return (a > 0) == (b > 0) and (a < 0) == (b < 0)


def load_rates(tf: str) -> dict:
    path = C.DATA_DIR / f"{C.SYMBOL}_{tf}.csv"
    rows = list(csv.DictReader(path.open(newline="", encoding="utf-8")))
    times = np.asarray([int(r["time"]) for r in rows], dtype=np.int64)
    return {
        "time": times,
        "open": np.asarray([float(r["open"]) for r in rows]),
        "high": np.asarray([float(r["high"]) for r in rows]),
        "low": np.asarray([float(r["low"]) for r in rows]),
        "close": np.asarray([float(r["close"]) for r in rows]),
    }


def prob_before_event(rates: dict, model: dict, epoch: int) -> float:
    """P(up) on the last CLOSED bar strictly before `epoch`."""
    i = bisect.bisect_left(rates["time"], int(epoch)) - 1
    if i < C.WARMUP_BARS - 1:
        raise ValueError(f"not enough closed bars before {epoch} (index {i})")
    x = compute_features(rates["open"], rates["high"], rates["low"],
                         rates["close"], index=i)
    return predict(model, x)


def main(argv=None) -> int:
    model = load_model()  # enforces hash 52cb3372828cca11
    rates = {tf: load_rates(tf) for tf in CHART_TFS}
    rows = list(csv.DictReader(PRED_CSV.open(newline="", encoding="utf-8")))
    scored = [r for r in rows if r.get("status") == "scored" and r.get("ai_score")]
    if not scored:
        raise SystemExit(f"no scored rows in {PRED_CSV}")

    out_rows: list[dict] = []
    base_scores: list[float] = []
    ai_scores: list[float] = []
    chart_scores: list[float] = []
    normal_scores: list[float] = []
    high_scores: list[float] = []
    ups: list[int] = []
    errors = 0

    for r in rows:
        row = dict(r)
        if r.get("status") != "scored" or not r.get("ai_score"):
            row.update({
                "p_M30": "", "p_H1": "", "p_D1": "", "tech_score": "",
                "fused_chart_normal": "", "fused_chart_high": "",
                "hint_chart_normal": "NONE", "hint_chart_high": "NONE",
            })
            out_rows.append(row)
            continue

        epoch = int(r["epoch"])
        probs: dict[str, float] = {}
        try:
            for tf in CHART_TFS:
                probs[tf] = prob_before_event(rates[tf], model, epoch)
        except ValueError as exc:
            errors += 1
            row.update({
                "p_M30": "", "p_H1": "", "p_D1": "", "tech_score": "",
                "fused_chart_normal": "", "fused_chart_high": "",
                "hint_chart_normal": "CHART_ERROR", "hint_chart_high": "CHART_ERROR",
                "chart_error": str(exc)[:200],
            })
            out_rows.append(row)
            continue

        tech = tech_score_from_probabilities(probs)
        news = float(r["ai_score"])
        impact = int(float(r.get("impact", 0) or 0))
        near_high = impact >= 2
        fn, wn = fuse(tech, news, near_high_impact=False)
        fh, wh = fuse(tech, news, near_high_impact=near_high)

        row.update({
            "p_M30": round(probs["M30"], 6),
            "p_H1": round(probs["H1"], 6),
            "p_D1": round(probs["D1"], 6),
            "tech_score": tech,
            "fused_chart_normal": fn,
            "fused_chart_high": fh,
            "hint_chart_normal": action_hint(fn),
            "hint_chart_high": action_hint(fh),
            "fusion_weights_normal": json.dumps(wn),
            "fusion_weights_high": json.dumps(wh),
        })
        out_rows.append(row)

        base_scores.append(float(r["baseline_score"]))
        ai_scores.append(news)
        chart_scores.append(tech)
        normal_scores.append(fn)
        high_scores.append(fh)
        ups.append(int(r["up"]))

    if not chart_scores:
        raise SystemExit("no chart probabilities could be computed")

    fieldnames = list(rows[0].keys()) + [
        "p_M30", "p_H1", "p_D1", "tech_score",
        "fused_chart_normal", "fused_chart_high",
        "hint_chart_normal", "hint_chart_high",
        "fusion_weights_normal", "fusion_weights_high", "chart_error",
    ]
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(out_rows)

    all_ups = [int(r["up"]) for r in rows]
    all_base = [float(r["baseline_score"]) for r in rows]
    summary = {
        "kind": "event-level fusion replay with REAL frozen-model chart score (NOT an EA backtest)",
        "model_hash": model["hash"],
        "chart_timeframes": list(CHART_TFS),
        "chart_bar_rule": "last closed bar strictly before event time; W1 excluded (no votes in tester)",
        "events_total": len(rows),
        "events_with_chart_and_ai": len(chart_scores),
        "chart_errors": errors,
        "weights": {
            "normal": {"tech": 1.5, "news": 1.0},
            "high_impact": {"tech": 2.0, "news": 1.0},
        },
        "hint_edges": {"buy": 0.10, "sell": -0.10},
        "baseline_all_events_24h": metrics(all_base, all_ups),
        "baseline_covered_24h": metrics(base_scores, ups),
        "ai_covered_24h": metrics(ai_scores, ups),
        "chart_covered_24h": metrics(chart_scores, ups),
        "fused_chart_normal_24h": metrics(normal_scores, ups),
        "fused_chart_high_24h": metrics(high_scores, ups),
        "agreement_chart_vs_ai": round(sum(agreement(c, a) for c, a in
                                          zip(chart_scores, ai_scores)) / len(chart_scores), 4),
        "agreement_fused_vs_chart": {
            "normal": round(sum(agreement(c, f) for c, f in
                                zip(chart_scores, normal_scores)) / len(chart_scores), 4),
            "high": round(sum(agreement(c, f) for c, f in
                              zip(chart_scores, high_scores)) / len(chart_scores), 4),
        },
        "bias_counts": {
            "chart": dict(Counter(bias_of(s) for s in chart_scores)),
            "fused_normal": dict(Counter(bias_of(s) for s in normal_scores)),
            "fused_high": dict(Counter(bias_of(s) for s in high_scores)),
        },
        "hint_counts": {
            "chart": dict(Counter(action_hint(s) for s in chart_scores)),
            "fused_normal": dict(Counter(action_hint(s) for s in normal_scores)),
            "fused_high": dict(Counter(action_hint(s) for s in high_scores)),
        },
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _write_report(summary)
    print(json.dumps(summary, indent=2))
    print(f"\npredictions -> {OUT_CSV}\nsummary -> {SUMMARY_JSON}\nreport -> {REPORT_MD}")
    return 0


def _write_report(s: dict) -> None:
    b = s["baseline_covered_24h"]
    a = s["ai_covered_24h"]
    c = s["chart_covered_24h"]
    fn = s["fused_chart_normal_24h"]
    fh = s["fused_chart_high_24h"]
    L = [
        "# Fusion replay with real frozen-model chart score",
        "",
        "> Event-level research only. No EA, order, threshold, preset or model was changed. "
        "NOT PROMOTED.",
        "",
        "## Method",
        "",
        f"- Frozen model: `PatternModel.mqh` hash `{s['model_hash']}` (hash enforced by parser).",
        f"- Chart score: mean P(up) on last closed {', '.join(s['chart_timeframes'])} bar "
        "strictly before the event, mapped to −1..+1 by `tech_score_from_probabilities()`.",
        "- W1 excluded because the tester has too few weekly bars to vote.",
        "- Features are the canonical `research.features` code that passed parity against MQL5.",
        f"- Events with both chart and AI scores: {s['events_with_chart_and_ai']} "
        f"(chart errors: {s['chart_errors']}).",
        f"- Profiles: normal 1.5 chart : 1 news; high-impact 2 chart : 1 news; "
        f"hints at >{s['hint_edges']['buy']} / <{s['hint_edges']['sell']}.",
        "",
        "## Results (24h labels)",
        "",
        "| Signal | n | AUC | Accuracy | Coverage | Mean up | Mean down |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, d in (("Deterministic news (baseline)", b), ("AI article score", a),
                    ("Frozen-model chart score", c),
                    ("Fused chart+AI normal 1.5:1", fn),
                    ("Fused chart+AI high 2:1", fh)):
        L.append(f"| {name} | {d['n']} | {d['auc']} | {d['accuracy']} | "
                 f"{d['coverage']} | {d['mean_score_up']} | {d['mean_score_down']} |")
    L += [
        "",
        f"- Chart vs AI agreement: {s['agreement_chart_vs_ai']}.",
        f"- Fused vs chart agreement: normal {s['agreement_fused_vs_chart']['normal']}, "
        f"high {s['agreement_fused_vs_chart']['high']}.",
        f"- Chart bias: {s['bias_counts']['chart']}.",
        f"- Fused bias (normal): {s['bias_counts']['fused_normal']}; "
        f"(high): {s['bias_counts']['fused_high']}.",
        f"- Fused hints (normal): {s['hint_counts']['fused_normal']}; "
        f"(high): {s['hint_counts']['fused_high']}.",
        "",
        "## Verdict",
        "",
    ]
    chart_auc = c["auc"] or 0
    base_auc = b["auc"] or 0
    best_fused = max(fn["auc"] or -1, fh["auc"] or -1)
    if best_fused <= chart_auc + 0.03:
        L.append(
            f"Adding the AI article score does **not** clearly improve the real chart "
            f"score on AUC (best fused {best_fused} vs chart {chart_auc}). "
            "The AI layer remains report-only and is NOT PROMOTED."
        )
    else:
        L.append(
            f"Fusion improves AUC over the real chart score ({best_fused} vs {chart_auc}). "
            "This is still event-level research: walk-forward + clean OOS comparison and "
            "a demo forward test are required before any EA use. Not promoted."
        )
    L += [
        "",
        f"For reference, the deterministic news score AUC on the same covered events was "
        f"{base_auc}. No live deployment. Frozen model `{s['model_hash']}` unchanged.",
    ]
    REPORT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
