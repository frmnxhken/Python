"""AI gateway news-only scorer (base Qwen2.5-1.5B-Instruct, prompt/few-shot).

This is report-only research: it produces a SCORE and a rationale for each
economic event using real article text published BEFORE the event. It never
places orders and never changes the frozen PatternBot model or EA.

No retraining, no LoRA, no fine-tuning. The model runs locally from the
Hugging Face cache with temperature=0. Deterministic caching is keyed by the
event identity plus the exact article SHA256 values, so a changed corpus
cannot silently reuse an old score.

Runtime is NOT stdlib: use ``.venv-lora\\Scripts\\python.exe`` (torch +
transformers are installed there). The scorer API accepts an injected
``chat_fn`` so offline tests need no model.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Callable

from .data import Event

HERE = Path(__file__).resolve().parent
PROMPTS_DIR = HERE / "prompts"
CACHE_DIR = HERE / "data" / "cache"
DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
PROMPT_VERSION = "article_v1"

ChatFn = Callable[[str], str]


def _num(v: float | None) -> str:
    return "NA" if v is None else f"{v:.6f}"


def format_articles(articles: list[dict[str, str]], max_chars: int = 4000) -> str:
    """Render pre-event articles, oldest first, with a hard total char budget."""
    if not articles:
        return "(none available before the event time)"
    ordered = sorted(articles, key=lambda a: int(a.get("published_epoch", 0) or 0))
    parts: list[str] = []
    used = 0
    for i, a in enumerate(ordered, 1):
        title = str(a.get("title", "") or "").strip()
        body = str(a.get("text", "") or "").strip()
        published = str(a.get("published_utc", "") or "")[:19]
        snippet = f"[{i}] {published} | {title}\n{body}"
        if used + len(snippet) > max_chars:
            room = max_chars - used
            if room < 80:
                break
            snippet = snippet[:room]
        parts.append(snippet)
        used += len(snippet)
        if used >= max_chars:
            break
    return "\n\n".join(parts)


def parse_score(raw: str) -> dict[str, Any]:
    """Extract the JSON object from a model reply, tolerating extra prose."""
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("model did not return a JSON object")
    obj = json.loads(raw[start:end + 1])
    score = max(-1.0, min(1.0, float(obj.get("score", 0.0))))
    conf = max(0.0, min(1.0, float(obj.get("confidence", 0.0))))
    bias = str(obj.get("bias", "neutral")).strip().lower()
    if bias not in ("bullish", "bearish", "neutral"):
        bias = "neutral"
    return {
        "score": round(score, 6),
        "bias": bias,
        "confidence": round(conf, 4),
        "rationale": str(obj.get("rationale", ""))[:300],
    }


def resolve_model_path(model: str = DEFAULT_MODEL) -> Path:
    """Find a locally cached snapshot; fail clearly instead of hitting network."""
    name = model.replace("/", "--")
    root = Path(os.environ.get("HF_HOME", str(Path.home() / ".cache" / "huggingface"))) / "hub"
    base = root / f"models--{name}" / "snapshots"
    snapshots = [p for p in base.glob("*") if p.is_dir()] if base.exists() else []
    if not snapshots:
        raise FileNotFoundError(f"no local snapshot for {model} under {base}")
    return sorted(snapshots)[-1]


class LocalQwen:
    """Local base Qwen backend with single and batched deterministic generation."""

    def __init__(self, model: str = DEFAULT_MODEL, max_new_tokens: int = 56):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        torch.set_num_threads(max(1, min(8, os.cpu_count() or 4)))
        path = resolve_model_path(model)
        print(f"AI gateway: loading base model {model} from {path}", flush=True)
        self.tok = AutoTokenizer.from_pretrained(str(path), local_files_only=True)
        # Batched decoder-only generation is only correct with LEFT padding.
        self.tok.padding_side = "left"
        self.mdl = AutoModelForCausalLM.from_pretrained(
            str(path), local_files_only=True, dtype=torch.float32,
        )
        self.mdl.eval()
        self.max_new_tokens = max_new_tokens
        self.end_id = self.tok.convert_tokens_to_ids("<|im_end|>")
        if self.end_id is None or self.end_id < 0:
            self.end_id = self.tok.eos_token_id
        self.pad_id = self.tok.convert_tokens_to_ids("<|endoftext|>")
        if self.pad_id is None or self.pad_id < 0:
            self.pad_id = self.end_id

    def _templated(self, prompt: str) -> str:
        return self.tok.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False, add_generation_prompt=True,
        )

    def chat(self, prompt: str) -> str:
        return self.chat_batch([prompt])[0]

    def chat_batch(self, prompts: list[str]) -> list[str]:
        texts = [self._templated(p) for p in prompts]
        enc = self.tok(texts, return_tensors="pt", padding=True)
        with self.torch.inference_mode():
            out = self.mdl.generate(
                **enc,
                do_sample=False,
                max_new_tokens=self.max_new_tokens,
                pad_token_id=self.pad_id,
                eos_token_id=self.end_id,
            )
        n_input = enc["input_ids"].shape[1]
        return [str(self.tok.decode(row[n_input:], skip_special_tokens=True))
                for row in out]


def make_local_chat_fn(model: str = DEFAULT_MODEL, max_new_tokens: int = 56) -> ChatFn:
    """Build a deterministic local chat function using base Qwen (no adapter)."""
    return LocalQwen(model=model, max_new_tokens=max_new_tokens).chat


class AIGatewayNewsScorer:
    def __init__(
        self,
        *,
        chat_fn: ChatFn | None = None,
        model: str = DEFAULT_MODEL,
        prompt_version: str = PROMPT_VERSION,
        cache_path: Path | None = None,
        audit_path: Path | None = None,
        max_article_chars: int = 1800,
    ):
        self.model = model
        self.prompt_version = prompt_version
        self.template = (PROMPTS_DIR / f"{prompt_version}.txt").read_text(encoding="utf-8")
        self.cache_path = Path(cache_path or CACHE_DIR / f"article_scores_{prompt_version}.json")
        self.audit_path = Path(audit_path or CACHE_DIR / f"article_audit_{prompt_version}.jsonl")
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache: dict[str, Any] = (
            json.loads(self.cache_path.read_text(encoding="utf-8"))
            if self.cache_path.exists() else {}
        )
        if chat_fn is not None:
            self._chat = chat_fn
            self._batch = None
        else:
            self.backend = LocalQwen(model=model)
            self._chat = self.backend.chat
            self._batch = self.backend.chat_batch
        self.max_article_chars = max_article_chars

    def cache_key(self, event: Event, articles: list[dict[str, str]]) -> str:
        digests = "|".join(sorted(str(a.get("sha256", "")) for a in articles))
        return f"{event.key}|{digests}|chars={self.max_article_chars}"

    def prompt_for(self, event: Event, articles: list[dict[str, str]]) -> str:
        import datetime as dt
        when = dt.datetime.fromtimestamp(event.time, dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        return (self.template
                .replace("__TITLE__", event.title)
                .replace("__CURRENCY__", event.currency)
                .replace("__IMPACT__", str(event.impact))
                .replace("__FORECAST__", _num(event.forecast))
                .replace("__PREV__", _num(event.prev))
                .replace("__ACTUAL__", f"{_num(event.actual)} ({when})")
                .replace("__ARTICLES__", format_articles(articles, self.max_article_chars)))

    def score(self, event: Event, articles: list[dict[str, str]]) -> dict[str, Any]:
        key = self.cache_key(event, articles)
        if key in self.cache:
            rec = dict(self.cache[key])
            rec["cached"] = True
            return rec
        t0 = time.time()
        raw = self._chat(self.prompt_for(event, articles))
        rec = parse_score(raw)
        rec.update({
            "model": self.model,
            "prompt_version": self.prompt_version,
            "latency_ms": int((time.time() - t0) * 1000),
            "cached": False,
            "articles": len(articles),
        })
        self.cache[key] = rec
        tmp = self.cache_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.cache, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.cache_path)
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"event": event.key, "key": key, **rec,
                                 "raw": raw[:1200]}, ensure_ascii=False) + "\n")
        return dict(rec)

    def score_batch(self, items: list[tuple[Event, list[dict[str, str]]]]) -> list[dict[str, Any]]:
        """Score many events in one batched generate call; cache hits are free."""
        pending: list[tuple[str, Event, list[dict[str, str]]]] = []
        results: dict[str, dict[str, Any]] = {}
        for e, arts in items:
            key = self.cache_key(e, arts)
            if key in self.cache:
                rec = dict(self.cache[key])
                rec["cached"] = True
                results[key] = rec
            else:
                pending.append((key, e, arts))
        if pending:
            if self._batch is None:
                raws = [self._chat(self.prompt_for(e, a)) for _, e, a in pending]
            else:
                t0 = time.time()
                prompts = [self.prompt_for(e, a) for _, e, a in pending]
                raws = self._batch(prompts)
                print(f"  batch of {len(pending)} generated in "
                      f"{int((time.time() - t0) * 1000)} ms", flush=True)
            with self.audit_path.open("a", encoding="utf-8") as fh:
                for (key, e, arts), raw in zip(pending, raws):
                    t1 = time.time()
                    try:
                        rec = parse_score(raw)
                    except Exception as exc:  # keep the other batch members
                        rec = {"error": f"{type(exc).__name__}: {exc}"}
                    rec.update({
                        "model": self.model,
                        "prompt_version": self.prompt_version,
                        "latency_ms": int((time.time() - t1) * 1000),
                        "cached": False,
                        "articles": len(arts),
                    })
                    self.cache[key] = rec
                    results[key] = dict(rec)
                    fh.write(json.dumps({"event": e.key, "key": key, **rec,
                                         "raw": raw[:1200]}, ensure_ascii=False) + "\n")
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.cache, indent=1, sort_keys=True), encoding="utf-8")
            os.replace(tmp, self.cache_path)
        return [results[self.cache_key(e, a)] for e, a in items]
