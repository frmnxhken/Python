"""News-only comparison: baseline PatternBot scorer vs AI gateway + real articles.

The AI gateway reads real news article text published BEFORE each event and
returns a score only. It never places orders and never changes the frozen
PatternBot model. This is EVENT-LEVEL RESEARCH, not an EA backtest/equity curve.

Run with the ML venv so local base Qwen is available:

    .\\.venv-lora\\Scripts\\python.exe -m comparison.compare_news_only --limit 3
    .\\.venv-lora\\Scripts\\python.exe -m comparison.compare_news_only
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brain.ai_gateway_news import AIGatewayNewsScorer  # noqa: E402
from brain.data import Event  # noqa: E402
from brain.evaluate import auc, metrics  # noqa: E402
from brain.heuristic import event_score  # noqa: E402

EVAL_JSONL = ROOT / "brain" / "lora" / "data" / "eval.jsonl"
ARTICLES_CSV = ROOT / "brain" / "data" / "news_articles.csv"
OUT_DIR = ROOT / "comparison"
PRED_CSV = OUT_DIR / "news_only_predictions.csv"
SUMMARY_JSON = OUT_DIR / "news_only_summary.json"


def load_events() -> tuple[list[Event], dict[str, dict]]:
    rows = [json.loads(l) for l in EVAL_JSONL.read_text(encoding="utf-8").splitlines()
            if l.strip()]
    events: list[Event] = []
    extras: dict[str, dict] = {}
    for row in rows:
        m = row["meta"]
        e = Event(
            time=int(m["time"]), currency=str(m.get("currency", "")),
            impact=int(m.get("impact", 0) or 0), title=str(m.get("title", "")),
            forecast=m.get("forecast"), prev=m.get("prev"), actual=m.get("actual"),
        )
        if e.key in extras:
            continue
        events.append(e)
        extras[e.key] = m
    events.sort(key=lambda e: e.time)
    return events, extras


def load_articles() -> list[dict[str, str]]:
    if not ARTICLES_CSV.exists():
        raise SystemExit(f"article corpus missing: {ARTICLES_CSV} (run brain.article_feed first)")
    with ARTICLES_CSV.open(newline="", encoding="utf-8") as fh:
        rows = [{k: str(r.get(k, "") or "") for k in r}
                for r in csv.DictReader(fh)]
    out = []
    for r in rows:
        ep = int(r.get("published_epoch", 0) or 0)
        if ep <= 0 or not r.get("text"):
            continue  # no reliable publish time -> never use it (no look-ahead)
        out.append(r)
    out.sort(key=lambda r: int(r["published_epoch"]))
    return out


def pre_event_articles(event: Event, corpus: list[dict[str, str]],
                       lookback_hours: int = 72, max_articles: int = 2) -> list[dict[str, str]]:
    """Strictly before the event time, within a bounded lookback window."""
    floor = event.time - lookback_hours * 3600
    hits = [a for a in corpus
            if floor <= int(a["published_epoch"]) < event.time
            and str(a.get("symbol", "XAUUSD")).upper() == "XAUUSD"]
    return hits[-max_articles:]


def _utc(epoch: int) -> str:
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="News-only baseline vs AI gateway comparison")
    ap.add_argument("--limit", type=int, default=0, help="score first N covered events (0 = all)")
    ap.add_argument("--lookback-hours", type=int, default=72)
    ap.add_argument("--max-articles", type=int, default=2)
    ap.add_argument("--max-token-chars", type=int, default=1800)
    ap.add_argument("--batch-size", type=int, default=8,
                    help="events per batched generate call (1 = sequential)")
    args = ap.parse_args(argv)

    events, extras = load_events()
    corpus = load_articles()
    print(f"events={len(events)} corpus_articles={len(corpus)} "
          f"corpus_range={_utc(int(corpus[0]['published_epoch']))} -> "
          f"{_utc(int(corpus[-1]['published_epoch']))}", flush=True)

    scorer = AIGatewayNewsScorer(max_article_chars=args.max_token_chars)
    predictions: list[dict] = []
    pending: list[tuple[Event, list[dict[str, str]]]] = []
    row_by_key: dict[str, dict] = {}
    for e in events:
        arts = pre_event_articles(e, corpus, args.lookback_hours, args.max_articles)
        base_score, base_f, surprise, pol, conf = event_score(e)
        row: dict = {
            "event_key": e.key,
            "time_utc": _utc(e.time),
            "epoch": e.time,
            "title": e.title,
            "impact": e.impact,
            "forecast": e.forecast if e.forecast is not None else "NA",
            "prev": e.prev if e.prev is not None else "NA",
            "actual": e.actual if e.actual is not None else "NA",
            "ret_24h": extras[e.key].get("ret"),
            "up": extras[e.key].get("up"),
            "article_count": len(arts),
            "article_ids": "|".join(a["article_id"] for a in arts),
            "article_published_utc": "|".join(
                _utc(int(a["published_epoch"])) for a in arts),
            "baseline_score": round(base_score, 6),
            "baseline_f": round(base_f, 6),
            "baseline_bias": "bullish" if base_score > 0 else "bearish" if base_score < 0 else "neutral",
        }
        if arts:
            if args.limit and len(pending) >= args.limit:
                row.update({"ai_score": "", "ai_bias": "", "ai_confidence": "",
                            "ai_rationale": "SKIPPED_BY_LIMIT", "ai_cached": "",
                            "ai_latency_ms": "", "status": "covered_not_scored"})
            else:
                pending.append((e, arts))
        else:
            row.update({"ai_score": "", "ai_bias": "", "ai_confidence": "",
                        "ai_rationale": "", "ai_cached": "", "ai_latency_ms": "",
                        "status": "no_pre_event_article"})
        row_by_key[e.key] = row
        predictions.append(row)

    batch_size = max(1, int(args.batch_size))
    print(f"scoring {len(pending)} covered events in batches of {batch_size}", flush=True)
    for i in range(0, len(pending), batch_size):
        chunk = pending[i:i + batch_size]
        try:
            recs = scorer.score_batch(chunk)
        except Exception as exc:  # isolate a bad batch, never lose the whole run
            print(f"  BATCH ERROR: {type(exc).__name__}: {exc}; retrying singly", flush=True)
            recs = []
            for e, a in chunk:
                try:
                    recs.append(scorer.score(e, a))
                except Exception as e2:
                    recs.append({"error": f"{type(e2).__name__}: {e2}"})
        for (e, _arts), ai in zip(chunk, recs):
            row = row_by_key[e.key]
            if "score" not in ai:
                row.update({"ai_score": "", "ai_bias": "", "ai_confidence": "",
                            "ai_rationale": f"SCORE_ERROR: {ai.get('error', 'unknown')}"[:300],
                            "ai_cached": "", "ai_latency_ms": "", "status": "score_error"})
                continue
            row.update({
                "ai_score": ai["score"], "ai_bias": ai["bias"],
                "ai_confidence": ai["confidence"], "ai_rationale": ai["rationale"],
                "ai_cached": ai["cached"], "ai_latency_ms": ai["latency_ms"],
                "status": "scored",
            })
        print(f"  batch {i // batch_size + 1}/{(len(pending) + batch_size - 1) // batch_size} done",
              flush=True)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with PRED_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(predictions[0].keys()))
        w.writeheader()
        w.writerows(predictions)

    scored_rows = [r for r in predictions if r["status"] == "scored"]
    ups = [int(r["up"]) for r in scored_rows]
    base_scores = [float(r["baseline_score"]) for r in scored_rows]
    ai_scores = [float(r["ai_score"]) for r in scored_rows]
    all_ups = [int(r["up"]) for r in predictions]
    all_base = [float(r["baseline_score"]) for r in predictions]
    agree = sum(1 for b, a in zip(base_scores, ai_scores)
                if (b > 0) == (a > 0) and (b < 0) == (a < 0))
    summary = {
        "kind": "event-level news-only research (NOT an EA backtest / no equity curve)",
        "events_total": len(predictions),
        "events_with_pre_event_article": sum(1 for r in predictions if r["article_count"]),
        "events_scored": len(scored_rows),
        "lookback_hours": args.lookback_hours,
        "max_articles": args.max_articles,
        "model": scorer.model,
        "prompt_version": scorer.prompt_version,
        "baseline_on_all_events_24h": metrics(all_base, all_ups),
        "baseline_on_covered_24h": metrics(base_scores, ups),
        "ai_gateway_on_covered_24h": metrics(ai_scores, ups),
        "directional_agreement_on_covered": {
            "n": len(scored_rows), "same": agree,
            "rate": round(agree / len(scored_rows), 4) if scored_rows else None,
        },
        "mean_ai_confidence": round(sum(float(r["ai_confidence"]) for r in scored_rows) /
                                    len(scored_rows), 4) if scored_rows else None,
        "ai_bias_counts": {b: sum(1 for r in scored_rows if r["ai_bias"] == b)
                           for b in ("bullish", "bearish", "neutral")},
        "baseline_bias_counts": {b: sum(1 for r in predictions if r["baseline_bias"] == b)
                                 for b in ("bullish", "bearish", "neutral")},
        "rank_corr_proxy_auc_ai_vs_baseline_labels": None,
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"\npredictions -> {PRED_CSV}\nsummary -> {SUMMARY_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
