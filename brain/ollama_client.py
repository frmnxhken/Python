"""Minimal Ollama /api/chat client using only the Python standard library.

No `requests` dependency (keeps the 2 GB VPS image small). temperature=0 for
determinism. Inject `chat_fn` for offline tests of the scoring pipeline.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from .config import OLLAMA_HOST, OLLAMA_MODEL, OLLAMA_TIMEOUT


class OllamaUnavailable(RuntimeError):
    """Ollama could not be reached; callers must not invent a decision."""


def chat(
    prompt: str,
    *,
    model: str | None = None,
    host: str | None = None,
    timeout: int | None = None,
    temperature: float = 0.0,
    chat_fn=None,
) -> str:
    if chat_fn is not None:
        return chat_fn(prompt)

    payload = {
        "model": model or OLLAMA_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": temperature},
    }
    target = (host or OLLAMA_HOST).rstrip("/") + "/api/chat"
    req = urllib.request.Request(
        target,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout or OLLAMA_TIMEOUT) as r:
            body = json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise OllamaUnavailable(f"Ollama not reachable at {target}: {exc}") from exc
    return body.get("message", {}).get("content", "")


def parse_json_object(text: str) -> dict:
    """Extract a single JSON object from a model reply (tolerates code fences)."""
    s = text.strip()
    if s.startswith("```"):
        parts = s.split("```", 2)
        s = parts[1] if len(parts) > 1 else s
        if s.lstrip().startswith("json"):
            s = s.lstrip()[4:]
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b <= a:
        raise ValueError(f"no JSON object in response: {text[:200]!r}")
    return json.loads(s[a : b + 1])
