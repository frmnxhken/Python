"""Render the news-only comparison report from generated CSV + summary JSON."""
from __future__ import annotations

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRED = HERE / "news_only_predictions.csv"
SUMMARY = HERE / "news_only_summary.json"
REPORT = HERE / "NEWS_ONLY_REPORT.md"


def _m(d: dict, key: str) -> str:
    v = d.get(key)
    return "n/a" if v is None else str(v)


def main() -> int:
    rows = list(csv.DictReader(PRED.open(newline="", encoding="utf-8")))
    s = json.loads(SUMMARY.read_text(encoding="utf-8"))
    b_all = s["baseline_on_all_events_24h"]
    b_cov = s["baseline_on_covered_24h"]
    ai = s["ai_gateway_on_covered_24h"]
    lines: list[str] = []
    A = lines.append
    A("# News-only comparison: PatternBot baseline vs AI gateway + real articles")
    A("")
    A("> Event-level research only. The AI gateway returns a **score**, never an order. "
      "No EA, model, threshold or preset was changed. Nothing here is promoted.")
    A("")
    A("## Scope and data")
    A("")
    A(f"- Events: **{s['events_total']}** unique high-impact USD releases "
      f"(`brain/lora/data/eval.jsonl`, 24h labels).")
    A(f"- Article corpus: real fxstreet-id / VIFX full article bodies fetched via JSON-LD "
      f"(`brain/data/news_articles.csv`).")
    A(f"- Events with at least one article published **before** the release: "
      f"**{s['events_with_pre_event_article']}**; actually scored: **{s['events_scored']}**.")
    A(f"- No-look-ahead: only articles with `published_epoch < event.time` and within "
      f"**{s['lookback_hours']}h** were used (max {s['max_articles']} newest articles). "
      "No article written after the release was shown to either scorer.")
    A(f"- AI model: **{s['model']}** (base Instruct, prompt/few-shot `{s['prompt_version']}`, "
      "temperature 0). No retraining, no LoRA adapter.")
    A("")
    A("## Results (24h forward return labels)")
    A("")
    A("| Scorer | Universe | n | AUC | Accuracy | Coverage | Mean score (up) | Mean score (down) |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    A(f"| PatternBot deterministic news score | all events | {b_all['n']} | {_m(b_all,'auc')} | "
      f"{_m(b_all,'accuracy')} | {_m(b_all,'coverage')} | {_m(b_all,'mean_score_up')} | "
      f"{_m(b_all,'mean_score_down')} |")
    A(f"| PatternBot deterministic news score | covered events | {b_cov['n']} | {_m(b_cov,'auc')} | "
      f"{_m(b_cov,'accuracy')} | {_m(b_cov,'coverage')} | {_m(b_cov,'mean_score_up')} | "
      f"{_m(b_cov,'mean_score_down')} |")
    A(f"| AI gateway + real article text | covered events | {ai['n']} | {_m(ai,'auc')} | "
      f"{_m(ai,'accuracy')} | {_m(ai,'coverage')} | {_m(ai,'mean_score_up')} | "
      f"{_m(ai,'mean_score_down')} |")
    A("")
    ag = s["directional_agreement_on_covered"]
    A(f"- Directional agreement on covered events: **{ag['same']}/{ag['n']} "
      f"({_m(ag,'rate')})**.")
    A(f"- Mean AI confidence: **{_m(s,'mean_ai_confidence')}**.")
    A(f"- AI bias counts: {s['ai_bias_counts']}.")
    A(f"- PatternBot bias counts (all events): {s['baseline_bias_counts']}.")
    A("")
    A("## All predictions")
    A("")
    A("`ret_24h` is the measured forward return; `up=1` means gold rose. "
      "Blank AI fields mean no pre-event article was available (or the run was limited).")
    A("")
    A("| Time (UTC) | Event | Art | Base | AI | AI bias | Conf | ret 24h | up | Rationale |")
    A("|---|---|---:|---:|---:|---|---:|---:|---:|---|")
    for r in rows:
        title = r["title"].replace("|", "/")[:44]
        rationale = r.get("ai_rationale", "").replace("|", "/").replace("\n", " ")[:100]
        A(f"| {r['time_utc']} | {title} | {r['article_count']} | "
          f"{_m(r,'baseline_score')} | {_m(r,'ai_score')} | {_m(r,'ai_bias')} | "
          f"{_m(r,'ai_confidence')} | {_m(r,'ret_24h')} | {_m(r,'up')} | {rationale} |")
    A("")
    A("## Verdict")
    A("")
    a_auc = ai.get("auc")
    b_auc = b_cov.get("auc")
    if a_auc is None or b_auc is None:
        A("Not enough labeled coverage to compare AUC. Treat the AI gateway as unvalidated.")
    elif a_auc > b_auc + 0.03:
        A("The AI gateway beats the deterministic news scorer on the covered events. "
          "This is still event-level research: a walk-forward + OOS backtest is required "
          "before any order impact is considered. Not promoted.")
    elif a_auc < b_auc - 0.03:
        A("The deterministic PatternBot news scorer beats the AI gateway on covered events. "
          "Keep the baseline; the AI output stays report-only. Not promoted.")
    else:
        A("No meaningful difference on covered events (within 0.03 AUC). "
          "The AI gateway is not promoted; deterministic baseline stays active.")
    A("")
    A("Never deploy this on a live account. Demo forward test only, and only after "
      "the full promotion gate passes.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"report -> {REPORT} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
