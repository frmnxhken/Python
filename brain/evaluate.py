"""Offline evaluation of news scorers on labeled XAUUSD events.

Compares the deterministic Phase D heuristic, an Ollama prompt scorer and a
seeded random baseline. This is EVENT-LEVEL RESEARCH - not an EA backtest, not
an equity curve, and not a model promotion. Run from the project root:

    .\\venv\\Scripts\\python.exe -m brain.evaluate --build-labels --scorers heuristic
    .\\venv\\Scripts\\python.exe -m brain.evaluate --scorers heuristic,random
    .\\venv\\Scripts\\python.exe -m brain.evaluate --scorers heuristic,llm --limit 50
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from .config import (LABELS_CSV, OLLAMA_MODEL, PROMPT_VERSION)
from .heuristic import event_score
from .labels import LabeledEvent, build_labels_csv, load_labels
from .news_scorer import NewsScorer
from .ollama_client import OllamaUnavailable

NEUTRAL = 0.05  # |score| below this is treated as abstain


def auc(scores: list[float], labels: list[int]) -> float | None:
    """Rank-based AUC (Mann-Whitney), tie-aware. Stdlib only."""
    pairs = sorted(zip(scores, labels))
    npos = sum(labels)
    nneg = len(labels) - npos
    if npos == 0 or nneg == 0:
        return None
    rank_sum = 0.0
    i = 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        avg_rank = (i + j) / 2 + 1
        for k in range(i, j + 1):
            if pairs[k][1] == 1:
                rank_sum += avg_rank
        i = j + 1
    return (rank_sum - npos * (npos + 1) / 2) / (npos * nneg)


def metrics(scores: list[float], ups: list[int]) -> dict:
    usable = [(s, u) for s, u in zip(scores, ups) if abs(s) >= NEUTRAL]
    acc = (
        sum(1 for s, u in usable if (s > 0) == (u == 1)) / len(usable)
        if usable else None
    )
    a = auc(scores, ups)
    nup = sum(ups)
    ndown = len(ups) - nup
    return {
        "n": len(scores),
        "coverage": round(len(usable) / len(scores), 4) if scores else None,
        "accuracy": round(acc, 4) if acc is not None else None,
        "auc": round(a, 4) if a is not None else None,
        "mean_score_up": round(sum(s for s, u in zip(scores, ups) if u == 1) / nup, 4) if nup else None,
        "mean_score_down": round(sum(s for s, u in zip(scores, ups) if u == 0) / ndown, 4) if ndown else None,
    }


def _scores_for(name: str, rows: list[LabeledEvent], args) -> list[float] | None:
    if name == "heuristic":
        return [event_score(r.event)[0] for r in rows]
    if name == "random":
        rng = random.Random(42)
        return [rng.uniform(-1.0, 1.0) for _ in rows]
    if name == "llm":
        scorer = NewsScorer(model=args.model, prompt_version=args.prompt_version)
        try:
            return [scorer.score(r.event)["score"] for r in rows]
        except OllamaUnavailable as exc:
            print(f"LLM SKIPPED: {exc}")
            return None
    raise SystemExit(f"unknown scorer: {name} (use heuristic,random,llm)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate news scorers on labeled events")
    ap.add_argument("--scorers", default="heuristic", help="comma list: heuristic,random,llm")
    ap.add_argument("--limit", type=int, default=0, help="first N events (0 = all)")
    ap.add_argument("--min-impact", type=int, default=2, help="2 = high only")
    ap.add_argument("--model", default=OLLAMA_MODEL)
    ap.add_argument("--prompt-version", default=PROMPT_VERSION)
    ap.add_argument("--build-labels", action="store_true", help="rebuild labels CSV first")
    ap.add_argument("--out", default=str(LABELS_CSV.parent / "eval_report.json"))
    args = ap.parse_args(argv)

    if args.build_labels or not LABELS_CSV.exists():
        n = build_labels_csv(min_impact=args.min_impact)
        print(f"labels built: {n} rows -> {LABELS_CSV}")

    rows = load_labels(LABELS_CSV)
    rows = [r for r in rows if r.event.impact >= args.min_impact]
    if args.limit:
        rows = rows[: args.limit]
    if not rows:
        raise SystemExit("no labeled events to evaluate")
    print(f"evaluating {len(rows)} events ...")

    results: dict[str, dict[str, dict]] = {}
    for name in [s.strip() for s in args.scorers.split(",") if s.strip()]:
        scores = _scores_for(name, rows, args)
        if scores is None:
            continue
        results[name] = {hz: metrics(scores, [r.ups[hz] for r in rows]) for hz in ("4h", "24h")}

    report = {
        "kind": "event-level research (NOT an EA backtest / no equity curve)",
        "n_events": len(rows),
        "min_impact": args.min_impact,
        "model": args.model if "llm" in args.scorers else None,
        "prompt_version": args.prompt_version if "llm" in args.scorers else None,
        "horizons": {"4h": "8 M30 bars", "24h": "48 M30 bars"},
        "results": results,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"\nreport -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
