"""Two-score news fusion for the Phase E bridge (report/demo only).

The EA computes a chart/technical score from the FROZEN PatternBot model.
The AI gateway computes a news score from real article text. Fusion combines
them into one bounded score and a direction HINT. The EA keeps every execution
decision: price, lot, SL/TP, spread, blackout, daily caps and risk guards.

No model/EA/preset changes. Not promoted. Demo forward only.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREDICTIONS_CSV = ROOT / "comparison" / "news_only_predictions.csv"

SNAPSHOT_SCHEMA_V1 = "phase_e_snapshot_v1"
DECISION_SCHEMA_V1 = "phase_e_decision_v1"
DECISION_SCHEMA_V2 = "phase_e_decision_v2"

# Only these fields may cross the Python -> EA boundary. Any field that could
# change execution (price, lot, sl, tp, expiry, volume) is forbidden.
ALLOWED_DECISION_FIELDS = {
    DECISION_SCHEMA_V1: {
        "schema", "in_response_to", "bar_epoch", "direction", "confidence",
        "fundamental_score", "rationale", "model", "prompt_version",
        "created_epoch",
    },
    DECISION_SCHEMA_V2: {
        "schema", "in_response_to", "bar_epoch", "direction", "action_hint",
        "confidence", "tech_score", "news_score", "combined_score",
        "weights", "near_high_impact", "news_events", "rationale", "model",
        "prompt_version", "created_epoch",
    },
}
FORBIDDEN_FIELDS = {"price", "lot", "volume", "sl", "tp", "expiration",
                    "expiry", "type_filling", "magic", "symbol", "deviation"}


def clamp(v: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(v)))


def fuse(tech_score: float, news_score: float, *, near_high_impact: bool = False,
         w_tech: float = 1.5, w_news: float = 1.0) -> tuple[float, dict]:
    """Weighted blend. Near HIGH-impact news the news weight rises: 2:1 tech:news.

    Returns (combined_score[-1..1], weights_descriptor).
    """
    wt = 2.0 if near_high_impact else w_tech
    wn = w_news
    combined = clamp((wt * clamp(tech_score) + wn * clamp(news_score)) /
                     (wt + wn))
    return round(combined, 6), {"tech": wt, "news": wn,
                                "profile": "high_impact" if near_high_impact else "normal"}


def action_hint(combined: float, buy_edge: float = 0.10,
                sell_edge: float = -0.10) -> str:
    """Map a combined score to a direction hint.

    0.10 / -0.10 correspond to the validated 0.55 / 0.45 probability edges
    under p = 0.5 + 0.5 * score.
    """
    if combined > buy_edge:
        return "BUY"
    if combined < sell_edge:
        return "SELL"
    return "NONE"


def sanitize_decision(decision: dict) -> dict:
    """Strip anything not explicitly allowed to cross into the EA."""
    schema = str(decision.get("schema", ""))
    allowed = ALLOWED_DECISION_FIELDS.get(schema)
    if allowed is None:
        raise ValueError(f"unknown decision schema: {schema!r}")
    bad = FORBIDDEN_FIELDS.intersection(decision)
    if bad:
        raise ValueError(f"decision contains forbidden execution fields: {sorted(bad)}")
    return {k: v for k, v in decision.items() if k in allowed}


def tech_score_from_probabilities(probs: dict) -> float:
    """Convert frozen-model P(up) values to a single [-1,+1] chart score."""
    vals = []
    for tf in ("M30", "H1", "D1"):
        p = probs.get(tf)
        if p is None:
            continue
        p = clamp(float(p), 0.0, 1.0)
        if abs(p - 0.5) < 1e-9:      # no information from this timeframe
            continue
        vals.append(p)
    if not vals:
        return 0.0
    mean_p = sum(vals) / len(vals)
    return round(clamp((mean_p - 0.5) * 2.0), 6)


def load_news_scores(path: Path = PREDICTIONS_CSV) -> dict[str, dict]:
    """event_key -> {'score', 'confidence', 'rationale'} from the validated run."""
    if not path.exists():
        return {}
    out: dict[str, dict] = {}
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r.get("status") != "scored" or not r.get("ai_score"):
                continue
            out[str(r["event_key"])] = {
                "score": float(r["ai_score"]),
                "confidence": float(r["ai_confidence"] or 0.0),
                "rationale": str(r.get("ai_rationale", "")),
                "impact": int(float(r.get("impact", 0) or 0)),
                "time": int(float(r.get("epoch", 0) or 0)),
            }
    return out


def event_key(event: dict) -> str:
    return f"{int(event['time'])}|{event['currency']}|{event['title']}"


def build_decision(snapshot: dict, news_scores: dict[str, dict], *,
                   min_news_events: int = 1) -> dict | None:
    """Create a v2 decision from a snapshot and cached news scores.

    Fail-closed: no usable news score -> no decision -> no entries.
    """
    if str(snapshot.get("schema", "")) != SNAPSHOT_SCHEMA_V1:
        raise ValueError("unexpected snapshot schema")
    technical = snapshot.get("technical") or {}
    tech = tech_score_from_probabilities(technical)
    bar_epoch = int(snapshot.get("bar_epoch", 0))
    known: list[tuple[dict, dict]] = []
    for evt in snapshot.get("news", []):
        if str(evt.get("currency", "")).upper() != "USD":
            continue
        rec = news_scores.get(event_key(evt))
        if rec is not None:
            known.append((evt, rec))
    if len(known) < min_news_events:
        return None

    near_high = any(int(float(e.get("impact", 0) or 0)) >= 2 and
                    abs(int(float(e.get("time", 0) or 0)) - bar_epoch) <= 1800
                    for e, _ in known)
    news = sum(r["score"] for _, r in known) / len(known)
    conf_news = sum(r["confidence"] for _, r in known) / len(known)
    combined, weights = fuse(tech, news, near_high_impact=near_high)
    hint = action_hint(combined)
    confidence = round(min(1.0, 0.5 * conf_news +
                           0.5 * min(1.0, abs(combined) * 2.0)), 4)
    import time
    decision = {
        "schema": DECISION_SCHEMA_V2,
        "in_response_to": int(snapshot["sequence"]),
        "bar_epoch": bar_epoch,
        "direction": hint,
        "action_hint": hint,
        "confidence": confidence,
        "tech_score": tech,
        "news_score": round(news, 6),
        "combined_score": combined,
        "weights": weights,
        "near_high_impact": near_high,
        "news_events": len(known),
        "rationale": "tech/news weighted fusion; " + "; ".join(
            f"{e.get('title','')}={r['score']:+.2f}" for e, r in known[:2]),
        "model": "base-qwen2.5-1.5b-article-v1+frozen-patternbot",
        "prompt_version": "article_v1",
        "created_epoch": int(time.time()),
    }
    return sanitize_decision(decision)


def selftest() -> int:
    news = {"1786464000|USD|Existing Home Sales": {
        "score": -0.4, "confidence": 0.7, "rationale": "test", "impact": 2,
        "time": 1786464000}}
    snap = {
        "schema": SNAPSHOT_SCHEMA_V1, "sequence": 7, "bar_epoch": 1786464000,
        "technical": {"M30": 0.40, "H1": 0.42, "D1": 0.44, "W1": 0.5},
        "news": [{"time": 1786464000, "currency": "USD", "impact": 2,
                  "title": "Existing Home Sales", "forecast": 4.0,
                  "prev": 4.09, "actual": None}],
    }
    d = build_decision(snap, news)
    assert d is not None and d["schema"] == DECISION_SCHEMA_V2, d
    assert d["action_hint"] == "SELL", d
    assert d["weights"]["profile"] == "high_impact", d
    assert d["in_response_to"] == 7 and d["bar_epoch"] == 1786464000
    assert "price" not in d and "lot" not in d and "sl" not in d
    c, w = fuse(0.5, -0.5)
    assert abs(c - (0.5 * 1.5 - 0.5) / 2.5) < 1e-9, (c, w)
    c2, w2 = fuse(0.5, -0.5, near_high_impact=True)
    assert c2 > c and w2["tech"] == 2.0, (c2, w2)  # tech is positive here
    print("FUSION SELFTEST PASS:", d)
    return 0


if __name__ == "__main__":
    raise SystemExit(selftest())
