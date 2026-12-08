"""Offline fusion replay on the existing 135-event news-only corpus.

This is EVENT-LEVEL RESEARCH, not an EA backtest and not a model promotion.

Important limitation: the corpus has no per-event chart/technical probabilities from
the frozen PatternBot model. The deterministic news score is therefore used as a
PROXY for the technical side. The replay answers a narrower question:

    Does adding the AI article score to the deterministic score improve ranking
    versus the deterministic score alone?

It does NOT validate the live Phase E bridge, where tech_score comes from the frozen
model's M30/H1/D1 probabilities. Both fusion profiles are reported:

    normal  = 1.5 technical-proxy : 1 news
    high    = 2.0 technical-proxy : 1 news   (impact >= 2 at event time)

Run with the light venv (stdlib only + brain.evaluate):

    .\\venv\\Scripts\\python.exe -m comparison.compare_fusion
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brain.evaluate import metrics  # noqa: E402
from brain.fusion import action_hint, fuse  # noqa: E402

PRED_CSV = ROOT / "comparison" / "news_only_predictions.csv"
OUT_CSV = ROOT / "comparison" / "fusion_predictions.csv"
SUMMARY_JSON = ROOT / "comparison" / "fusion_summary.json"
REPORT_MD = ROOT / "comparison" / "FUSION_REPORT.md"


def bias_of(score: float) -> str:
    return "bullish" if score > 0.05 else "bearish" if score < -0.05 else "neutral"


def agreement(a: float, b: float) -> bool:
    return (a > 0) == (b > 0) and (a < 0) == (b < 0)


def main(argv=None) -> int:
    rows = list(csv.DictReader(PRED_CSV.open(newline="", encoding="utf-8")))
    scored = [r for r in rows if r.get("status") == "scored" and r.get("ai_score")]
    if not scored:
        raise SystemExit(f"no scored rows in {PRED_CSV}")

    out_rows: list[dict] = []
    normal_scores: list[float] = []
    high_scores: list[float] = []
    base_scores: list[float] = []
    ai_scores: list[float] = []
    ups: list[int] = []

    for r in rows:
        row = dict(r)
        if r.get("status") != "scored" or not r.get("ai_score"):
            row.update({
                "tech_proxy_score": "", "fused_normal": "", "fused_high": "",
                "hint_normal": "NONE", "hint_high": "NONE",
                "fused_normal_bias": "neutral", "fused_high_bias": "neutral",
            })
            out_rows.append(row)
            continue

        tech = float(r["baseline_score"])
        news = float(r["ai_score"])
        impact = int(float(r.get("impact", 0) or 0))
        near_high = impact >= 2

        fn, wn = fuse(tech, news, near_high_impact=False)
        fh, wh = fuse(tech, news, near_high_impact=near_high)
        hn = action_hint(fn)
        hh = action_hint(fh)

        row.update({
            "tech_proxy_score": round(tech, 6),
            "fused_normal": fn,
            "fused_high": fh,
            "hint_normal": hn,
            "hint_high": hh,
            "fused_normal_bias": bias_of(fn),
            "fused_high_bias": bias_of(fh),
            "fusion_weights_normal": json.dumps(wn),
            "fusion_weights_high": json.dumps(wh),
        })
        out_rows.append(row)

        base_scores.append(tech)
        ai_scores.append(news)
        normal_scores.append(fn)
        high_scores.append(fh)
        ups.append(int(r["up"]))

    # Union of all keys: unscored rows lack the fusion weight fields.
    fieldnames = list(rows[0].keys()) + [
        "tech_proxy_score", "fused_normal", "fused_high",
        "hint_normal", "hint_high", "fused_normal_bias", "fused_high_bias",
        "fusion_weights_normal", "fusion_weights_high",
    ]
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(out_rows)

    all_ups = [int(r["up"]) for r in rows]
    all_base = [float(r["baseline_score"]) for r in rows]
    summary = {
        "kind": "event-level fusion replay (NOT an EA backtest / no equity curve)",
        "technical_side": "PROXY = deterministic news score; no per-event chart probabilities in corpus",
        "events_total": len(rows),
        "events_scored": len(scored),
        "weights": {
            "normal": {"tech": 1.5, "news": 1.0},
            "high_impact": {"tech": 2.0, "news": 1.0},
        },
        "hint_edges": {"buy": 0.10, "sell": -0.10},
        "baseline_all_events_24h": metrics(all_base, all_ups),
        "baseline_covered_24h": metrics(base_scores, ups),
        "ai_covered_24h": metrics(ai_scores, ups),
        "fused_normal_covered_24h": metrics(normal_scores, ups),
        "fused_high_covered_24h": metrics(high_scores, ups),
        "agreement_with_baseline": {
            "normal": round(sum(agreement(b, f) for b, f in zip(base_scores, normal_scores)) /
                            len(base_scores), 4),
            "high": round(sum(agreement(b, f) for b, f in zip(base_scores, high_scores)) /
                          len(base_scores), 4),
        },
        "agreement_with_ai": {
            "normal": round(sum(agreement(a, f) for a, f in zip(ai_scores, normal_scores)) /
                            len(ai_scores), 4),
            "high": round(sum(agreement(a, f) for a, f in zip(ai_scores, high_scores)) /
                          len(ai_scores), 4),
        },
        "fused_bias_counts": {
            "normal": dict(Counter(bias_of(s) for s in normal_scores)),
            "high": dict(Counter(bias_of(s) for s in high_scores)),
        },
        "hint_counts": {
            "normal": dict(Counter(action_hint(s) for s in normal_scores)),
            "high": dict(Counter(action_hint(s) for s in high_scores)),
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
    fn = s["fused_normal_covered_24h"]
    fh = s["fused_high_covered_24h"]
    L = [
        "# Offline fusion replay: deterministic + AI news score",
        "",
        "> Event-level research only. The EA was not involved, no order was placed, "
        "and no model, threshold or preset was changed. NOT PROMOTED.",
        "",
        "## Limitation (read first)",
        "",
        "The 135-event corpus contains no per-event chart probabilities from the frozen "
        "PatternBot model. The **deterministic news score is used as a proxy for the "
        "technical side**. This replay therefore answers only: *does adding the AI "
        "article score improve the deterministic news score?* It does **not** validate "
        "the live Phase E bridge, where `tech_score` comes from frozen-model "
        "M30/H1/D1 probabilities.",
        "",
        f"- Events: {s['events_total']}; scored rows: {s['events_scored']}.",
        "- Normal profile: 1.5 technical-proxy : 1 news.",
        "- High-impact profile: 2.0 technical-proxy : 1 news (all 126 scored events are impact 2).",
        f"- Hints mapped at combined score > {s['hint_edges']['buy']} = BUY, "
        f"< {s['hint_edges']['sell']} = SELL.",
        "",
        "## Results (24h labels, covered events)",
        "",
        "| Signal | n | AUC | Accuracy | Coverage | Mean up | Mean down |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, d in (("Deterministic (proxy)", b), ("AI article score", a),
                    ("Fused normal 1.5:1", fn), ("Fused high 2:1", fh)):
        L.append(f"| {name} | {d['n']} | {d['auc']} | {d['accuracy']} | "
                 f"{d['coverage']} | {d['mean_score_up']} | {d['mean_score_down']} |")
    L += [
        "",
        f"- Fused normal agreement with deterministic: {s['agreement_with_baseline']['normal']}; "
        f"with AI: {s['agreement_with_ai']['normal']}.",
        f"- Fused high agreement with deterministic: {s['agreement_with_baseline']['high']}; "
        f"with AI: {s['agreement_with_ai']['high']}.",
        f"- Fused bias counts (normal): {s['fused_bias_counts']['normal']}.",
        f"- Fused bias counts (high): {s['fused_bias_counts']['high']}.",
        f"- Hint counts (normal): {s['hint_counts']['normal']}.",
        f"- Hint counts (high): {s['hint_counts']['high']}.",
        "",
        "## Verdict",
        "",
    ]
    best = max((fn["auc"] or -1), (fh["auc"] or -1))
    base_auc = b["auc"] or 0
    if best <= base_auc + 0.03:
        L.append(
            "Fusion does **not** clearly beat the deterministic score on AUC "
            f"(best fused {best} vs baseline {base_auc}). The AI article score adds no "
            "measurable ranking value in this proxy replay. It stays report-only and "
            "is NOT PROMOTED."
        )
    else:
        L.append(
            f"Fusion improves AUC ({best} vs baseline {base_auc}) in this proxy replay. "
            "This is still event-level research: a real chart-score replay, walk-forward "
            "+ OOS comparison and demo forward test are required before any EA use. "
            "Not promoted."
        )
    L += [
        "",
        "No live deployment. Frozen model `52cb3372828cca11` unchanged.",
    ]
    REPORT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
