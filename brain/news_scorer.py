"""LLM news scorer with a deterministic per-event cache and audit trail.

Deployable on the 2 GB VPS: stdlib only, Ollama over local HTTP, versioned
prompt, temperature 0. Python returns a SCORE ONLY - the EA keeps all execution
authority (see PLAN-2026-11-20-03/-04/-05).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .config import CACHE_DIR, OLLAMA_MODEL, PROMPT_VERSION
from .data import Event
from .ollama_client import chat, parse_json_object

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def _num(v: float | None) -> str:
    return "NA" if v is None else f"{v:.6f}"


class NewsScorer:
    """Score each event once, cache by (time|currency|title), audit everything."""

    def __init__(
        self,
        *,
        model: str = OLLAMA_MODEL,
        prompt_version: str = PROMPT_VERSION,
        cache_path: Path | None = None,
        audit_path: Path | None = None,
        chat_fn=None,
    ):
        self.model = model
        self.prompt_version = prompt_version
        self.cache_path = Path(cache_path or CACHE_DIR / f"scores_{prompt_version}.json")
        self.audit_path = Path(audit_path or CACHE_DIR / f"audit_{prompt_version}.jsonl")
        self.chat_fn = chat_fn
        self.template = (PROMPTS_DIR / f"{prompt_version}.txt").read_text(encoding="utf-8")
        self.cache: dict = (
            json.loads(self.cache_path.read_text(encoding="utf-8"))
            if self.cache_path.exists()
            else {}
        )

    def prompt_for(self, e: Event) -> str:
        return (
            self.template.replace("__TITLE__", e.title)
            .replace("__IMPACT__", str(e.impact))
            .replace("__FORECAST__", _num(e.forecast))
            .replace("__PREV__", _num(e.prev))
            .replace("__ACTUAL__", _num(e.actual))
        )

    def score(self, e: Event) -> dict:
        """Return a structured decision. Raises OllamaUnavailable on link failure."""
        if e.key in self.cache:
            rec = dict(self.cache[e.key])
            rec["cached"] = True
            return rec

        t0 = time.time()
        raw = chat(self.prompt_for(e), model=self.model, chat_fn=self.chat_fn)
        obj = parse_json_object(raw)
        score = max(-1.0, min(1.0, float(obj.get("score", 0.0))))
        rec = {
            "score": round(score, 6),
            "bias": str(obj.get("bias", "neutral")),
            "confidence": round(max(0.0, min(1.0, float(obj.get("confidence", 0.0)))), 4),
            "rationale": str(obj.get("rationale", ""))[:300],
            "model": self.model,
            "prompt_version": self.prompt_version,
            "latency_ms": int((time.time() - t0) * 1000),
            "cached": False,
        }
        self.cache[e.key] = rec
        self._persist()
        self._audit(e, rec, raw)
        return dict(rec)

    def _persist(self) -> None:
        tmp = self.cache_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.cache, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.cache_path)  # atomic for the forwarder/consumer

    def _audit(self, e: Event, rec: dict, raw: str) -> None:
        row = {"event": e.key, **rec, "raw": raw[:1000]}
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
