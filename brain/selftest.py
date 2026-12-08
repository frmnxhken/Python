"""Offline self-tests for the news-scorer package. No Ollama required.

    .\\venv\\Scripts\\python.exe -m brain.selftest
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from .config import NEWS_CALENDAR_CSV
from .data import Event, load_calendar
from .evaluate import auc
from .heuristic import event_score, polarity
from .labels import load_labels
from .news_scorer import NewsScorer


def test_heuristic() -> None:
    assert polarity("Initial Jobless Claims") == 1
    assert polarity("CPI (YoY)") == -1
    e = Event(1, "USD", 2, "CPI (YoY)", 3.3, 3.2, 3.1)
    score, f, surprise, pol, conf = event_score(e)
    assert score == 1.0 and pol == -1 and conf == 1.0
    assert abs(surprise - (-0.2)) < 1e-9
    assert abs(f - 0.9) < 1e-9  # 0.5 + 0.5*0.8*1.0
    e2 = Event(2, "USD", 2, "Nonfarm Payrolls", 180.0, 165.0, 250.0)
    assert event_score(e2)[0] == -1.0
    print("  heuristic: OK")


def test_auc() -> None:
    assert auc([0.1, 0.9], [0, 1]) == 1.0
    assert auc([0.9, 0.1], [0, 1]) == 0.0
    assert auc([0.5, 0.5], [0, 1]) == 0.5
    print("  auc: OK")


def test_calendar_and_labels() -> None:
    events = load_calendar(NEWS_CALENDAR_CSV)
    assert len(events) > 100, len(events)
    labels = load_labels()
    assert len(labels) > 100, len(labels)
    assert all(r.entry_time <= r.event.time for r in labels)
    print(f"  calendar {len(events)} events, labels {len(labels)} rows: OK")


def test_llm_pipeline() -> None:
    seen: dict = {}

    def fake_chat(prompt: str) -> str:
        seen["prompt"] = prompt
        return 'Here you go:\n```json\n{"score": -0.42, "bias": "gold_down", "confidence": 0.7, "rationale": "test"}\n```'

    with tempfile.TemporaryDirectory() as td:
        cache = Path(td) / "scores.json"
        audit = Path(td) / "audit.jsonl"
        scorer = NewsScorer(cache_path=cache, audit_path=audit, chat_fn=fake_chat)
        e = Event(1767372300, "USD", 2, "S&P Global Manufacturing PMI", 52.3, 52.2, 51.8)
        rec = scorer.score(e)
        assert rec["score"] == -0.42 and rec["bias"] == "gold_down"
        assert rec["cached"] is False
        for token in ("__TITLE__", "__FORECAST__", "__ACTUAL__"):
            assert token not in seen["prompt"]
        assert "S&P Global Manufacturing PMI" in seen["prompt"]
        assert "52.300000" in seen["prompt"] and "51.800000" in seen["prompt"]

        rec2 = scorer.score(e)
        assert rec2["cached"] is True and rec2["score"] == -0.42
        assert seen["prompt"] and cache.exists() and audit.exists()
        saved = json.loads(cache.read_text(encoding="utf-8"))
        assert e.key in saved
        assert len(audit.read_text(encoding="utf-8").splitlines()) == 1
    print("  llm pipeline (prompt/parse/cache/audit): OK")


def main() -> int:
    print("brain selftest:")
    test_heuristic()
    test_auc()
    test_calendar_and_labels()
    test_llm_pipeline()
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
