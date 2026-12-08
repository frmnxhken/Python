"""Phase E decision service: turns an EA snapshot into a validated AI decision.

Contract from PLAN-2026-11-20-03 (Python returns a SCORE, never an order):

  snapshot_<sequence>.json  ->  decision_<sequence>.json

The model behind this service is the Kaggle-trained QLoRA adapter
(`results/lora_self/adapter`, Qwen2.5-1.5B-Instruct, step 120). Its real
holdout outputs are cached in `results/lora_self/predictions.json`; that cache
is the deterministic source used for comparison and replay so the bridge is
reproducible without loading a 1.5B model on the Windows PC.

For genuinely new events `--live-adapter` loads the PEFT adapter and asks it
for a score. If the adapter/cache cannot produce a score, NO decision file is
written and the EA halts new entries (fail-closed).

Run from the project root:
    .\\venv\\Scripts\\python.exe -m brain.bridge.decision_service --selftest
    .\\venv\\Scripts\\python.exe -m brain.bridge.decision_service --snapshot <file>
    .\\venv\\Scripts\\python.exe -m brain.bridge.decision_service --events --out comparison/ai_bridge_decisions.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from ..config import NEWS_STRENGTH
from ..data import Event
from ..fusion import (build_decision, load_news_scores, sanitize_decision,
                      selftest as fusion_selftest, DECISION_SCHEMA_V2)

ROOT = Path(__file__).resolve().parent.parent.parent
SNAPSHOT_SCHEMA = "phase_e_snapshot_v1"
DECISION_SCHEMA = "phase_e_decision_v1"
MODEL_ID = "kaggle-qlora-qwen2.5-1.5b-step120"
CACHE_PATH = ROOT / "results" / "lora_self" / "predictions.json"


def event_key(event: dict) -> str:
    """Stable key matching the Kaggle predictions.json / brain cache contract."""
    return f"{int(event['time'])}|{event['currency']}|{event['title']}"


class KaggleModel:
    """Score news events with the Kaggle LoRA outputs (cache first)."""

    def __init__(self, cache_path: Path = CACHE_PATH, live_adapter: bool = False):
        self.cache = {
            p["event_key"]: float(p["score"])
            for p in json.loads(Path(cache_path).read_text(encoding="utf-8"))
        }
        self.live_adapter = live_adapter
        self._model = None
        self._tok = None

    def _load_adapter(self) -> None:
        if self._model is not None:
            return
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
            from peft import PeftModel
        except ImportError as exc:
            raise RuntimeError(f"live adapter packages missing: {exc}") from exc
        base = "Qwen/Qwen2.5-1.5B-Instruct"
        adapter = ROOT / "results" / "lora_self" / "adapter"
        tok = AutoTokenizer.from_pretrained(base)
        if tok.pad_token_id is None:
            tok.pad_token = tok.eos_token
        use_cuda = torch.cuda.is_available()
        qcfg = (BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                   bnb_4bit_compute_dtype=torch.float16,
                                   bnb_4bit_use_double_quant=True) if use_cuda else None)
        model = AutoModelForCausalLM.from_pretrained(
            base, quantization_config=qcfg,
            torch_dtype=None if qcfg else torch.float32,
            device_map="auto" if qcfg else None,
        )
        self._model = PeftModel.from_pretrained(model, str(adapter)).eval()
        self._tok = tok

    def _live_score(self, event: dict) -> float:
        """Score an event not in the cache using the real adapter (greedy)."""
        self._load_adapter()
        import torch
        from ..ollama_client import parse_json_object
        from ..news_scorer import PROMPTS_DIR
        template = (PROMPTS_DIR / "v1.txt").read_text(encoding="utf-8")
        prompt = (template.replace("__TITLE__", str(event["title"]))
                  .replace("__IMPACT__", str(event.get("impact", 2)))
                  .replace("__FORECAST__", _num(event.get("forecast")))
                  .replace("__PREV__", _num(event.get("prev")))
                  .replace("__ACTUAL__", _num(event.get("actual"))))
        ids = self._tok.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=True,
            add_generation_prompt=True, return_tensors="pt").to(self._model.device)
        with torch.inference_mode():
            out = self._model.generate(**ids, max_new_tokens=64, do_sample=False,
                                       pad_token_id=self._tok.pad_token_id)
        text = self._tok.decode(out[0][ids.input_ids.shape[1]:], skip_special_tokens=True)
        try:
            return max(-1.0, min(1.0, float(parse_json_object(text).get("score", 0.0))))
        except (ValueError, TypeError):
            raise RuntimeError(f"adapter returned unparseable score: {text[:120]!r}")

    def score(self, event: dict) -> tuple[float, str]:
        key = event_key(event)
        if key in self.cache:
            return self.cache[key], "cache"
        if self.live_adapter:
            return self._live_score(event), "adapter"
        raise KeyError(f"no model score for {key} (use --live-adapter for new events)")


def _num(v) -> str:
    return "NA" if v is None else f"{float(v):.6f}"


def decide(snapshot: dict, model: KaggleModel) -> dict | None:
    """Return a decision JSON, or None when the model cannot decide (fail closed)."""
    if snapshot.get("schema") != SNAPSHOT_SCHEMA:
        raise ValueError(f"unexpected snapshot schema: {snapshot.get('schema')!r}")
    scores: list[tuple[float, str]] = []
    for evt in snapshot.get("news", []):
        if str(evt.get("currency", "")).upper() != "USD":
            continue
        try:
            s, _src = model.score(evt)
        except (KeyError, RuntimeError):
            continue
        scores.append((s, str(evt.get("title", ""))))
    if not scores:
        return None  # no fresh, validated model output -> EA must halt

    # High impact first, then mean of the usable model scores.
    fundamental = sum(s for s, _ in scores) / len(scores)
    f = 0.5 + 0.5 * NEWS_STRENGTH * fundamental
    direction = "BUY" if f > 0.55 else ("SELL" if f < 0.45 else "NONE")
    return {
        "schema": DECISION_SCHEMA,
        "in_response_to": int(snapshot["sequence"]),
        "bar_epoch": int(snapshot["bar_epoch"]),
        "direction": direction,
        "confidence": round(min(1.0, abs(fundamental)), 4),
        "fundamental_score": round(fundamental, 6),
        "rationale": "Kaggle QLoRA score(s): " + "; ".join(
            f"{t}={s:+.2f}" for s, t in scores[:3]),
        "model": MODEL_ID,
        "prompt_version": "v1",
        "created_epoch": int(time.time()),
    }


def decide_fusion(snapshot: dict, news_scores: dict | None = None) -> dict | None:
    """Two-score fusion (EA technical score + AI news score). Fail-closed.

    The returned object contains a HINT and scores only - never order fields.
    """
    scores = load_news_scores() if news_scores is None else news_scores
    decision = build_decision(snapshot, scores)
    return sanitize_decision(decision) if decision is not None else None


def snapshot_for_event(event: dict, sequence: int) -> dict:
    """Wrap one event in a minimal snapshot (used by --events replay mode)."""
    return {
        "schema": SNAPSHOT_SCHEMA,
        "symbol": "XAUUSD",
        "bar_epoch": int(event["time"]),
        "sequence": sequence,
        "news": [event],
        "technical": {"quorum_vote": "NONE", "M30": 0.5, "H1": 0.5, "D1": 0.5,
                      "W1": 0.5, "tech_score": 0.0},
        "account": {},
        "positions": [],
        "spread_points": 0,
        "min_stop_points": 0,
    }


def write_atomic(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _selftest() -> int:
    sample = {
        "time": 1786464000, "currency": "USD", "impact": 2,
        "title": "Existing Home Sales", "forecast": 4.0, "prev": 4.09, "actual": None,
    }
    model = KaggleModel()
    d = decide(snapshot_for_event(sample, 1), model)
    assert d is not None and d["schema"] == DECISION_SCHEMA
    assert d["in_response_to"] == 1 and d["bar_epoch"] == sample["time"]
    assert d["direction"] == "SELL", d
    assert d["fundamental_score"] == -1.0
    print("SELFTEST PASS:", json.dumps(d))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Phase E Kaggle-model decision service")
    ap.add_argument("--snapshot", type=Path, help="EA snapshot JSON to process")
    ap.add_argument("--events", action="store_true",
                    help="replay brain/lora/data/eval.jsonl through the bridge")
    ap.add_argument("--out", type=Path, help="output path (decision JSON or JSONL)")
    ap.add_argument("--live-adapter", action="store_true",
                    help="allow loading the real PEFT adapter for uncached events")
    ap.add_argument("--fusion", action="store_true",
                    help="use EA technical score + AI news score fusion (v2 decision)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--selftest-fusion", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return _selftest()
    if args.selftest_fusion:
        return fusion_selftest()
    if args.fusion:
        if not args.snapshot:
            raise SystemExit("--fusion requires --snapshot")
        snap = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
        decision = decide_fusion(snap)
        if decision is None:
            print("NO DECISION (fail closed) - EA will halt new entries")
            return 2
        out = args.out or args.snapshot.with_name(
            f"decision_{snap['sequence']}.json")
        write_atomic(out, decision)
        print(f"fusion decision -> {out}")
        print(json.dumps(decision, indent=2))
        return 0
    model = KaggleModel(live_adapter=args.live_adapter)
    if args.snapshot:
        snap = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
        decision = decide(snap, model)
        if decision is None:
            print("NO DECISION (fail closed) - EA will halt new entries")
            return 2
        out = args.out or args.snapshot.with_name(
            f"decision_{snap['sequence']}.json")
        write_atomic(out, decision)
        print(f"decision -> {out}")
        print(json.dumps(decision, indent=2))
        return 0
    if args.events:
        src = ROOT / "brain" / "lora" / "data" / "eval.jsonl"
        out = args.out or ROOT / "comparison" / "ai_bridge_decisions.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        n = 0
        with out.open("w", encoding="utf-8") as fh:
            for line in src.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                meta = json.loads(line)["meta"]
                evt = {
                    "time": meta["time"], "currency": meta["currency"],
                    "impact": meta["impact"], "title": meta["title"],
                    "forecast": meta["forecast"], "prev": meta["prev"],
                    "actual": meta["actual"],
                }
                d = decide(snapshot_for_event(evt, n + 1), model)
                if d is not None:
                    fh.write(json.dumps({"event_key": event_key(evt), **d}) + "\n")
                    n += 1
        print(f"bridge decisions: {n} -> {out}")
        return 0
    raise SystemExit("use --snapshot, --events or --selftest")


if __name__ == "__main__":
    raise SystemExit(main())
