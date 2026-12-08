"""Build a LoRA instruction dataset from the labeled news events.

The training target is derived from the *forward return* label in
``brain/data/news_labels.csv``. It is a research target, not a human rating.

CRITICAL — deployment fidelity:
  At inference the EA/bridge calls the scorer BEFORE the release, so ``actual``
  is unavailable (NA). By default this builder blanks ``actual`` in every
  training example to avoid leaking information that cannot exist at runtime.
  Use ``--use-actual`` only for an explicitly labeled upper-bound experiment;
  it MUST NOT be deployed.

Temporal split (no shuffle, no future->past leakage): the first 70% of events
by time are training, the last 30% are evaluation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from ..config import DATA_DIR, LABELS_CSV, PROMPTS_DIR
from ..data import Event
from ..labels import load_labels

PLACEMENTS = ("__TITLE__", "__IMPACT__", "__FORECAST__", "__PREV__", "__ACTUAL__")


def _num(v: float | None) -> str:
    return "NA" if v is None else f"{v:.6f}"


def render_prompt(template: str, e: Event) -> str:
    """Identical to NewsScorer.prompt_for (single 'user' message, prompt v1)."""
    out = (
        template.replace("__TITLE__", e.title)
        .replace("__IMPACT__", str(e.impact))
        .replace("__FORECAST__", _num(e.forecast))
        .replace("__PREV__", _num(e.prev))
        .replace("__ACTUAL__", _num(e.actual))
    )
    leftover = [p for p in PLACEMENTS if p in out]
    if leftover:
        raise ValueError(f"unresolved prompt tokens: {leftover}")
    return out


def target_for(e: Event, ret: float, horizon: str, scale: float) -> dict:
    """Map a forward return to the prompt v1 score convention."""
    score = round(max(-1.0, min(1.0, ret / scale)), 4)
    bias = "gold_up" if score > 0.05 else "gold_down" if score < -0.05 else "neutral"
    return {
        "score": score,
        "bias": bias,
        "confidence": round(abs(score), 4),
        "rationale": (
            f"Dataset target: {horizon} forward XAUUSD return {ret * 100:+.3f}% "
            f"after {e.title}."
        ),
    }


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(
    *,
    labels_csv: Path = LABELS_CSV,
    prompt_version: str = "v1",
    horizon: str = "24h",
    scale: float = 0.005,
    train_frac: float = 0.7,
    use_actual: bool = False,
    limit: int = 0,
    out_dir: Path | None = None,
) -> dict:
    out_dir = Path(out_dir or (DATA_DIR.parent / "lora" / "data"))
    out_dir.mkdir(parents=True, exist_ok=True)
    template = (PROMPTS_DIR / f"{prompt_version}.txt").read_text(encoding="utf-8")
    rows = sorted(load_labels(labels_csv), key=lambda r: r.event.time)
    if limit:
        rows = rows[:limit]
    if len(rows) < 2:
        raise SystemExit("need at least 2 labeled events")

    cut = max(1, min(len(rows) - 1, int(len(rows) * train_frac)))
    splits = {"train": rows[:cut], "eval": rows[cut:]}
    counts: dict[str, int] = {}
    for name, part in splits.items():
        records = []
        for r in part:
            # Blank actual by default: the bridge scores before the release.
            evt = r.event if use_actual else Event(
                r.event.time, r.event.currency, r.event.impact, r.event.title,
                r.event.forecast, r.event.prev, None,
            )
            ret = r.returns[horizon]
            target = target_for(evt, ret, horizon, scale)
            records.append({
                "messages": [
                    {"role": "user", "content": render_prompt(template, evt)},
                    {"role": "assistant", "content": json.dumps(
                        target, ensure_ascii=False, separators=(",", ":"))},
                ],
                "meta": {
                    "split": name,
                    "event_key": evt.key,
                    "time": evt.time,
                    "currency": evt.currency,
                    "impact": evt.impact,
                    "title": evt.title,
                    "forecast": evt.forecast,
                    "prev": evt.prev,
                    "actual": evt.actual,
                    "horizon": horizon,
                    "ret": ret,
                    "up": r.ups[horizon],
                    "heur_score": r.heur_score,
                },
            })
        path = out_dir / f"{name}.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        counts[name] = len(records)

    manifest = {
        "kind": "research-only LoRA dataset (NOT adopted / NOT an EA backtest)",
        "source_labels": str(labels_csv),
        "source_labels_sha256": _sha256(labels_csv),
        "prompt_file": f"brain/prompts/{prompt_version}.txt",
        "prompt_sha256": _sha256(PROMPTS_DIR / f"{prompt_version}.txt"),
        "prompt_version": prompt_version,
        "horizon": horizon,
        "score_scale": scale,
        "train_frac": train_frac,
        "actual_in_prompt": bool(use_actual),
        "leakage_warning": (
            "actual was BLANKED to match pre-release inference"
            if not use_actual else
            "EXPERIMENT ONLY: actual included; not deployable, information "
            "unavailable at inference time"
        ),
        "rows": counts,
        "train_last_time": splits["train"][-1].event.time,
        "eval_first_time": splits["eval"][0].event.time,
        "files": {k: str(out_dir / f"{k}.jsonl") for k in splits},
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build a LoRA dataset from labeled events")
    ap.add_argument("--labels", type=Path, default=LABELS_CSV)
    ap.add_argument("--prompt-version", default="v1")
    ap.add_argument("--horizon", choices=("4h", "24h"), default="24h")
    ap.add_argument("--score-scale", type=float, default=0.005,
                    help="return size mapping to |score| 1.0 (default 0.5%%)")
    ap.add_argument("--train-frac", type=float, default=0.7)
    ap.add_argument("--use-actual", action="store_true",
                    help="EXPERIMENT ONLY: leaks post-release information")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out-dir", type=Path)
    args = ap.parse_args(argv)
    manifest = build(
        labels_csv=args.labels, prompt_version=args.prompt_version,
        horizon=args.horizon, scale=args.score_scale,
        train_frac=args.train_frac, use_actual=args.use_actual,
        limit=args.limit, out_dir=args.out_dir,
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
