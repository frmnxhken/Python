"""Derive event -> forward XAUUSD return labels from M30 history.

EVALUATION ONLY. No look-ahead: entry is the close of the last M30 bar that
starts at or before the event; forward closes are strictly later bars, so the
bar containing the event cannot leak into the entry price. Horizons are 4h and
24h (8 and 48 M30 bars). The frozen trading model is untouched.
"""
from __future__ import annotations

import bisect
import csv
from dataclasses import dataclass
from pathlib import Path

from .config import (CURRENCY, LABELS_CSV, M30_CSV, NEWS_CALENDAR_CSV,
                     NEWS_MIN_IMPACT)
from .data import Event, load_calendar, load_m30
from .heuristic import event_score

HORIZONS = {"4h": 8, "24h": 48}  # M30 bar counts


@dataclass(frozen=True)
class LabeledEvent:
    event: Event
    entry_time: int
    entry_close: float
    heur_score: float
    surprise: float | None
    polarity: int
    returns: dict[str, float]
    ups: dict[str, int]


def label_events(events, bars, *, currency: str = CURRENCY,
                 min_impact: int = NEWS_MIN_IMPACT) -> list[LabeledEvent]:
    times = [b.time for b in bars]
    need = max(HORIZONS.values())
    out: list[LabeledEvent] = []
    for e in events:
        if e.currency.upper() != currency.upper():
            continue
        if e.impact < min_impact:
            continue
        i = bisect.bisect_right(times, e.time) - 1
        if i < 0 or i + need >= len(bars):
            continue  # not enough forward history
        entry = bars[i].close
        hs, _f, surprise, pol, _conf = event_score(e)
        rets: dict[str, float] = {}
        ups: dict[str, int] = {}
        for name, k in HORIZONS.items():
            r = bars[i + k].close / entry - 1.0
            rets[name] = r
            ups[name] = 1 if r > 0 else 0
        out.append(LabeledEvent(e, bars[i].time, entry, hs, surprise, pol, rets, ups))
    return out


def _maybe(s: str) -> float | None:
    s = (s or "").strip()
    return None if (not s or s.upper() == "NA") else float(s)


def _n(v: float | None) -> str:
    return "NA" if v is None else f"{v:.6f}"


def write_labels(rows: list[LabeledEvent], path: Path = LABELS_CSV) -> None:
    with Path(path).open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([
            "time", "currency", "impact", "title", "forecast", "prev", "actual",
            "entry_time", "entry_close", "heur_score", "surprise", "polarity",
            "ret_4h", "up_4h", "ret_24h", "up_24h",
        ])
        for r in rows:
            e = r.event
            w.writerow([
                e.time, e.currency, e.impact, e.title,
                _n(e.forecast), _n(e.prev), _n(e.actual),
                r.entry_time, f"{r.entry_close:.4f}", f"{r.heur_score:.6f}",
                _n(r.surprise), r.polarity,
                f"{r.returns['4h']:.8f}", r.ups["4h"],
                f"{r.returns['24h']:.8f}", r.ups["24h"],
            ])


def load_labels(path: Path = LABELS_CSV) -> list[LabeledEvent]:
    out: list[LabeledEvent] = []
    with Path(path).open(newline="", encoding="utf-8") as fh:
        for d in csv.DictReader(fh):
            e = Event(
                int(d["time"]), d["currency"], int(d["impact"]), d["title"],
                _maybe(d["forecast"]), _maybe(d["prev"]), _maybe(d["actual"]),
            )
            out.append(LabeledEvent(
                e, int(d["entry_time"]), float(d["entry_close"]),
                float(d["heur_score"]), _maybe(d["surprise"]), int(d["polarity"]),
                {"4h": float(d["ret_4h"]), "24h": float(d["ret_24h"])},
                {"4h": int(d["up_4h"]), "24h": int(d["up_24h"])},
            ))
    return out


def build_labels_csv(*, min_impact: int = NEWS_MIN_IMPACT,
                    path: Path = LABELS_CSV) -> int:
    """Convenience: load both CSVs, label them, write the labeled dataset."""
    events = load_calendar(NEWS_CALENDAR_CSV)
    bars = load_m30(M30_CSV)
    rows = label_events(events, bars, min_impact=min_impact)
    write_labels(rows, path)
    return len(rows)
