"""Merge a LoRA adapter into Qwen2.5 and emit an Ollama Modelfile.

The merged model is a LOCAL dev artifact. Adoption requires the full gate
(temporal holdout + walk-forward + OOS + demo forward); no live deployment.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .train_lora import DEFAULT_BASE, SELF_DIR, deps


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Merge LoRA adapter and write Ollama Modelfile")
    ap.add_argument("--adapter", type=Path, default=SELF_DIR / "adapter")
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--out", type=Path, default=SELF_DIR / "merged")
    ap.add_argument("--tag", default="qwen-news-lora:dev")
    args = ap.parse_args(argv)

    missing = deps()
    if missing:
        raise SystemExit(f"missing packages: {', '.join(missing)} (see brain/lora/README.md)")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel

    tok = AutoTokenizer.from_pretrained(args.base)
    model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.float16)
    model = PeftModel.from_pretrained(model, str(args.adapter))
    merged = model.merge_and_unload()
    args.out.mkdir(parents=True, exist_ok=True)
    merged.save_pretrained(args.out, safe_serialization=True)
    tok.save_pretrained(args.out)

    model_file = args.out / "Modelfile"
    model_file.write_text(
        f"FROM .\nPARAMETER temperature 0\n"
        f"PARAMETER num_predict 128\n",
        encoding="utf-8",
    )
    (args.out / "export_info.json").write_text(json.dumps({
        "base": args.base, "adapter": str(args.adapter),
        "tag": args.tag, "status": "dev-only, not adopted",
    }, indent=2), encoding="utf-8")
    print(f"merged model -> {args.out}")
    print(f"create the Ollama model with:\n  ollama create {args.tag} -f \"{model_file}\"")
    print("Then point NEWS/model at the new tag ONLY after the evaluation gate passes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
