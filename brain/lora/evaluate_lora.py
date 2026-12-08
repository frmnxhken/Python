"""Evaluate a trained LoRA adapter on the held-out temporal split.

Event-level research only: no equity curve, no EA backtest, no promotion.
Reports AUC / accuracy / coverage against the deterministic heuristic on the
SAME eval rows. Requires the ML environment (see README.md).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..data import Event
from ..evaluate import metrics
from ..heuristic import event_score
from ..ollama_client import parse_json_object
from .train_lora import DEFAULT_BASE, DEFAULT_DATA, SELF_DIR, deps, load_records


def _event(meta: dict) -> Event:
    return Event(
        int(meta["time"]), meta["currency"], int(meta["impact"]),
        meta["title"], meta["forecast"], meta["prev"], meta["actual"],
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate a LoRA adapter on held-out events")
    ap.add_argument("--adapter", type=Path, default=SELF_DIR / "adapter")
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--eval", type=Path, default=DEFAULT_DATA / "eval.jsonl")
    ap.add_argument("--out", type=Path, default=SELF_DIR / "eval_report.json")
    ap.add_argument("--quant", choices=("4bit", "none"), default="4bit")
    ap.add_argument("--max-new-tokens", type=int, default=128)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args(argv)

    missing = deps()
    if missing:
        raise SystemExit(f"missing packages: {', '.join(missing)} (see brain/lora/README.md)")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel

    rows = load_records(args.eval)
    if args.limit:
        rows = rows[: args.limit]
    tok = AutoTokenizer.from_pretrained(args.base)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16
    qcfg = None
    if args.quant == "4bit":
        qcfg = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=compute_dtype, bnb_4bit_use_double_quant=True,
        )
    model = AutoModelForCausalLM.from_pretrained(
        args.base, quantization_config=qcfg,
        torch_dtype=None if qcfg else compute_dtype,
        device_map="auto" if qcfg else None,
    )
    model = PeftModel.from_pretrained(model, str(args.adapter))
    model.eval()

    # Both horizons come from the source labels CSV, never from inference.
    try:
        from ..labels import load_labels
        look = {r.event.key: r for r in load_labels()}
        ups4 = [look[_event(r["meta"]).key].ups["4h"] for r in rows]
        ups24 = [look[_event(r["meta"]).key].ups["24h"] for r in rows]
    except (OSError, KeyError) as exc:
        print(f"WARNING: could not load both horizons from labels CSV ({exc}); "
              "using the dataset's single-horizon label")
        ups4 = ups24 = [int(r["meta"].get("up", 0)) for r in rows]

    lora_scores: list[float] = []
    heur_scores: list[float] = []
    parse_errors = 0
    for row in rows:
        prompt = row["messages"][0]["content"]
        ids = tok.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=True,
            add_generation_prompt=True, return_tensors="pt",
        ).to(model.device)
        with torch.inference_mode():
            out = model.generate(
                **ids, max_new_tokens=args.max_new_tokens,
                do_sample=False, pad_token_id=tok.pad_token_id,
            )
        text = tok.decode(out[0][ids.input_ids.shape[1]:], skip_special_tokens=True)
        try:
            obj = parse_json_object(text)
            score = max(-1.0, min(1.0, float(obj.get("score", 0.0))))
        except (ValueError, TypeError):
            score, parse_errors = 0.0, parse_errors + 1
        lora_scores.append(score)
        evt = _event(row["meta"])
        heur_scores.append(event_score(evt)[0])

    report = {
        "kind": "event-level research (NOT an EA backtest / no equity curve)",
        "status": "EXPERIMENTAL - not adopted, not promoted",
        "adapter": str(args.adapter), "base": args.base,
        "n_events": len(rows), "parse_errors": parse_errors,
        "horizons": {"4h": ups4, "24h": ups24},
        "results": {
            "lora": {"4h": metrics(lora_scores, ups4), "24h": metrics(lora_scores, ups24)},
            "heuristic": {"4h": metrics(heur_scores, ups4),
                          "24h": metrics(heur_scores, ups24)},
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"\nreport -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
