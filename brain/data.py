"""CSV loaders for the exported news calendar and the M30 reference series."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Event:
    time: int
    currency: str
    impact: int
    title: str
    forecast: float | None
    prev: float | None
    actual: float | None

    @property
    def released(self) -> bool:
        return self.actual is not None

    @property
    def key(self) -> str:
        """Stable cache key: event time + currency + title."""
        return f"{self.time}|{self.currency}|{self.title}"


@dataclass(frozen=True)
class Bar:
    time: int
    close: float


def _num(s: str) -> float | None:
    s = (s or "").strip()
    if not s or s.upper() == "NA":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _decode(path: Path) -> str:
    b = Path(path).read_bytes()
    if b[:2] == b"\xff\xfe":
        return b.decode("utf-16", errors="replace")
    return b.decode("utf-8-sig", errors="replace")


def load_calendar(path: Path) -> list[Event]:
    """Load NewsCalendar.csv (UTF-16 LE from MT5, UTF-8 also accepted)."""
    text = _decode(path).lstrip("\ufeff")
    rows = [r for r in csv.reader(io.StringIO(text)) if r]

    # Skip the header by locating the first epoch-looking token. The export may
    # prefix the header with a stray '?' from the BOM; tolerate that.
    start = 0
    for i, r in enumerate(rows):
        t = r[0].strip().lstrip("?")
        if t.isdigit() and len(t) >= 9:
            start = i
            break

    out: list[Event] = []
    for r in rows[start:]:
        if len(r) < 7:
            continue
        t = r[0].strip().lstrip("?")
        if not t.isdigit():
            continue
        out.append(Event(
            time=int(t),
            currency=r[1].strip(),
            impact=int(_num(r[2]) or 0),
            title=r[3].strip(),
            forecast=_num(r[4]),
            prev=_num(r[5]),
            actual=_num(r[6]),
        ))
    out.sort(key=lambda e: e.time)
    return out


def load_m30(path: Path) -> list[Bar]:
    """Load research/data/XAUUSD_M30.csv (time,open,high,low,close,tick_volume)."""
    out: list[Bar] = []
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            out.append(Bar(int(r["time"]), float(r["close"])))
    out.sort(key=lambda b: b.time)
    return out
