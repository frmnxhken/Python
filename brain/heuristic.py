"""Deterministic single-event news scorer.

Direct port of CNewsFilter::Polarity() and the per-event part of
FundamentalScore() from MQL5/Include/NewsCalendar.mqh (Phase D production
logic). Kept as the baseline the LLM scorer must beat. No MQL5 calls, no I/O.

Score convention: -1..+1 where POSITIVE = gold (XAUUSD) expected UP.
This matches FundamentalScore's f = 0.5 + 0.5 * strength * norm.
"""
from __future__ import annotations

from .data import Event

# Higher-than-expected value pushes gold UP for these (weak-USD) releases.
GOLD_UP_WORDS = ("unemploy", "jobless", "claims", "deficit", "budget", "trade balance")


def polarity(title: str) -> int:
    s = (title or "").lower()
    gold = -1  # default: stronger USD -> base asset down (gold down)
    for w in GOLD_UP_WORDS:
        if w in s:
            gold = 1
    # XAUUSD: base "XAU" is not a currency, so USD (quote) keeps gold polarity.
    return gold


def impact_weight(impact: int) -> float:
    if impact >= 2:
        return 1.0
    if impact >= 1:
        return 0.6
    return 0.3


def event_score(event: Event, strength: float = 0.8):
    """Return (score[-1..1], f[0..1], surprise, polarity, confidence).

    For a single event, FundamentalScore's sum has one term so norm = raw.
    Released events use actual-vs-forecast (confidence 1.0); future/unreleased
    events use forecast-vs-prev and ignore any actual in the CSV (confidence 0.5).
    """
    p = polarity(event.title)
    if event.released:
        surprise = event.actual - (event.forecast or 0.0)
        conf = 1.0
    else:
        surprise = (event.forecast or 0.0) - (event.prev or 0.0)
        conf = 0.5

    if abs(surprise) < 1e-12:
        return 0.0, 0.5, 0.0, p, conf

    raw = p * (1.0 if surprise > 0 else -1.0) * impact_weight(event.impact) * conf
    score = max(-1.0, min(1.0, raw))
    f = 0.5 + 0.5 * strength * score
    return score, f, surprise, p, conf
