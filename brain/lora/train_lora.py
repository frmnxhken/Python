"""QLoRA fine-tuning of Qwen2.5-1.5B-Instruct on labeled news events.

RESEARCH EXPERIMENT ONLY (PLAN-2026-11-20-06). Not adopted, not promoted, no EA
change. Python still returns a SCORE ONLY if a trained adapter is ever used.

Requires a separate ML environment (see requirements-lora.txt); the stdlib-only
runtime venv does NOT have torch. Use --dry-run on the normal venv to inspect
the resolved configuration without installing anything.
"""
from __future__ import annotations

import argparse
import faulthandler
import importlib
import inspect
import json
import os
import shutil
import time
import zipfile
from pathlib import Path

LORA_DIR = Path(__file__).resolve().parent
# Self-contained output directory for the trained LoRA "self" model.
SELF_DIR = LORA_DIR / "self"
DEFAULT_BASE = "Qwen/Qwen2.5-1.5B-Instruct"
DEFAULT_OUT = SELF_DIR / "adapter"
DEFAULT_DATA = LORA_DIR / "data"
SELF_DIR.mkdir(parents=True, exist_ok=True)


def make_train_args(TrainingArguments, **kwargs):
    """Keep only kwargs supported by the installed transformers version."""
    params = inspect.signature(TrainingArguments.__init__).parameters
    supported = {k: v for k, v in kwargs.items() if k in params}
    dropped = sorted(set(kwargs) - set(supported))
    if dropped:
        print(f"TrainingArguments: dropping unsupported args {dropped}")
    if "warmup_ratio" not in params and "warmup_steps" in params and "warmup_ratio" in kwargs:
        supported["warmup_steps"] = 2
    return TrainingArguments(**supported)


CK_PREFIX = "checkpoint-"


def checkpoint_root(out: Path) -> Path:
    return out / "trainer"


def list_checkpoints(root: Path) -> list[Path]:
    """Trainer checkpoint directories, oldest first / newest last."""
    if not root.exists():
        return []
    found = []
    for p in root.iterdir():
        if p.is_dir() and p.name.startswith(CK_PREFIX):
            suffix = p.name[len(CK_PREFIX):]
            if suffix.isdigit():
                found.append(p)
    return sorted(found, key=lambda p: int(p.name[len(CK_PREFIX):]))


def publish_adapter(checkpoint: Path | None, out: Path, step: int,
                    epoch=None, done: bool = False) -> dict:
    """Mirror the newest LoRA weights to a stable adapter.zip + status file."""
    out.mkdir(parents=True, exist_ok=True)
    if checkpoint is not None:
        for name in ("adapter_model.safetensors", "adapter_model.bin",
                     "adapter_config.json"):
            src = checkpoint / name
            if src.exists():
                shutil.copy2(src, out / name)
    tmp = out / "adapter.zip.tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        # Top-level files only: the trainer/ checkpoint tree is NOT part of the
        # downloadable adapter (it holds optimizer state and is much larger).
        for p in sorted(out.iterdir()):
            if p.is_file() and p.name not in ("adapter.zip", "adapter.zip.tmp"):
                z.write(p, p.name)
    os.replace(tmp, out / "adapter.zip")
    status = {
        "step": step,
        "epoch": round(epoch, 3) if epoch is not None else None,
        "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": "COMPLETE" if done else "CHECKPOINT - training may still be running",
        "checkpoint": checkpoint.name if checkpoint is not None else None,
    }
    (out / "checkpoint_status.json").write_text(
        json.dumps(status, indent=2), encoding="utf-8")
    return status


def deps() -> list[str]:
    missing = []
    for name in ("torch", "transformers", "peft", "bitsandbytes", "accelerate"):
        try:
            importlib.import_module(name)
        except ImportError:
            missing.append(name)
    return missing


def load_records(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()]
    for r in rows:
        if "messages" not in r or len(r["messages"]) != 2:
            raise ValueError(f"bad record in {path}: expected user+assistant messages")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fine-tune Qwen2.5 with LoRA (research only)")
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--train", type=Path, default=DEFAULT_DATA / "train.jsonl")
    ap.add_argument("--eval", type=Path, default=DEFAULT_DATA / "eval.jsonl")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--epochs", type=float, default=3.0)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument("--max-len", type=int, default=1536)
    ap.add_argument("--lora-r", type=int, default=16)
    ap.add_argument("--lora-alpha", type=int, default=32)
    ap.add_argument("--dropout", type=float, default=0.05)
    ap.add_argument("--quant", choices=("4bit", "none"), default="4bit")
    ap.add_argument("--save-steps", type=int, default=20,
                    help="write a resumable checkpoint every N optimizer steps")
    ap.add_argument("--keep-checkpoints", type=int, default=3)
    ap.add_argument("--resume", type=Path, default=None,
                    help="explicit checkpoint dir (default: auto-detect newest)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--progress-every", type=int, default=5,
                    help="print a 'training alive' line every N optimizer steps (0 = off)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    # Optional hang diagnostics: LORA_FAULT_DUMP_SECONDS=120 prints a Python stack
    # every 120 s, so a stalled checkpoint save is identifiable from the log alone.
    dump_secs = int(os.environ.get("LORA_FAULT_DUMP_SECONDS", "0") or 0)
    if dump_secs > 0:
        faulthandler.dump_traceback_later(dump_secs, repeat=True)
        print(f"faulthandler: stack dump every {dump_secs}s", flush=True)

    train = load_records(args.train)
    ev = load_records(args.eval)
    cfg = {
        "base_model": args.base,
        "quant": args.quant,
        "epochs": args.epochs, "lr": args.lr,
        "batch": args.batch, "grad_accum": args.grad_accum,
        "max_len": args.max_len,
        "lora": {"r": args.lora_r, "alpha": args.lora_alpha, "dropout": args.dropout},
        "rows": {"train": len(train), "eval": len(ev)},
        "out": str(args.out),
        "checkpoints": {
            "save_steps": args.save_steps,
            "keep": args.keep_checkpoints,
            "resume": str(args.resume) if args.resume else "auto",
        },
    }
    missing = deps()
    if args.dry_run:
        print(json.dumps({"mode": "dry-run", "config": cfg,
                          "missing_packages": missing}, indent=2))
        if missing:
            print("\nInstall the ML environment first (see brain/lora/README.md).")
        return 0
    if missing:
        raise SystemExit(f"missing packages: {', '.join(missing)} (see brain/lora/README.md)")

    import torch
    from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
                              Trainer, TrainerCallback, TrainingArguments)
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

    class CheckpointMirror(TrainerCallback):
        def __init__(self, out, keep, progress_every=5):
            self.out, self.keep = out, keep
            self.progress_every = progress_every

        def on_step_end(self, args, state, control, **kwargs):
            step = int(getattr(state, "global_step", 0) or 0)
            if self.progress_every and step % self.progress_every == 0:
                print(f"step={step} epoch={getattr(state, 'epoch', 0):.3f}: "
                      "training alive", flush=True)
            return control

        def on_save(self, args, state, control, **kwargs):
            step = int(getattr(state, "global_step", 0) or 0)
            print(f"checkpoint step={step}: model checkpoint written, "
                  "publishing adapter.zip", flush=True)
            ck = checkpoint_root(self.out) / f"{CK_PREFIX}{step}"
            if not ck.exists():
                print(f"checkpoint step={step}: directory missing, "
                      "nothing to publish", flush=True)
                return control
            st = publish_adapter(ck, self.out, step, getattr(state, "epoch", None))
            print(f"checkpoint step={step}: adapter.zip ready ({st['status']}) "
                  "- resuming training", flush=True)
            return control

    if not torch.cuda.is_available():
        print("WARNING: no CUDA GPU visible; training will be very slow on CPU.")
    torch.manual_seed(args.seed)

    tok = AutoTokenizer.from_pretrained(args.base, trust_remote_code=False)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token

    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16
    quant_cfg = None
    if args.quant == "4bit":
        quant_cfg = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=compute_dtype,
            bnb_4bit_use_double_quant=True,
        )
    model = AutoModelForCausalLM.from_pretrained(
        args.base, quantization_config=quant_cfg,
        torch_dtype=None if quant_cfg else compute_dtype,
        device_map="auto" if quant_cfg else None,
    )
    model.config.use_cache = False
    if quant_cfg:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

    lora = LoraConfig(
        r=args.lora_r, lora_alpha=args.lora_alpha, lora_dropout=args.dropout,
        bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(model, lora)
    model.print_trainable_parameters()

    def encode(rec: dict) -> dict:
        prompt = rec["messages"][0]["content"]
        answer = rec["messages"][1]["content"]
        # Mirror inference exactly: Ollama applies the Qwen chat template.
        head = tok.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=False,
            add_generation_prompt=True,
        )
        head_ids = tok(head, add_special_tokens=False)["input_ids"]
        tail_ids = tok(answer, add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
        ids = (head_ids + tail_ids)[: args.max_len]
        labels = ([-100] * len(head_ids) + tail_ids)[: args.max_len]
        return {"input_ids": ids, "labels": labels}

    def collate(batch):
        width = max(len(x["input_ids"]) for x in batch)
        ids, labs, attn = [], [], []
        for x in batch:
            pad = width - len(x["input_ids"])
            ids.append(x["input_ids"] + [tok.pad_token_id] * pad)
            labs.append(x["labels"] + [-100] * pad)
            attn.append([1] * len(x["input_ids"]) + [0] * pad)
        return {
            "input_ids": torch.tensor(ids, dtype=torch.long),
            "labels": torch.tensor(labs, dtype=torch.long),
            "attention_mask": torch.tensor(attn, dtype=torch.long),
        }

    from torch.utils.data import Dataset

    class Records(Dataset):
        def __init__(self, rows):
            self.rows = [encode(r) for r in rows]

        def __len__(self):
            return len(self.rows)

        def __getitem__(self, i):
            return self.rows[i]

    targs = make_train_args(
        TrainingArguments,
        output_dir=str(checkpoint_root(args.out)),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_ratio=0.03,
        logging_steps=10,
        save_strategy="steps",
        save_steps=args.save_steps,
        save_total_limit=args.keep_checkpoints,
        save_safetensors=True,
        # Skip optimizer/scheduler/RNG serialization. On this Windows + transformers
        # 5.23 setup Trainer stalled in that stage, leaving an incomplete checkpoint
        # (no trainer_state.json) and never reaching on_save(). Model weights and
        # trainer_state.json are still written, so a fresh optimizer resume works.
        save_only_model=True,
        bf16=use_bf16,
        fp16=torch.cuda.is_available() and not use_bf16,
        gradient_checkpointing=True,
        optim="paged_adamw_8bit" if quant_cfg else "adamw_torch",
        report_to=[],
        seed=args.seed,
    )
    # Resume from the explicit checkpoint, else auto-detect the newest COMPLETE
    # one. An interrupted checkpoint has no trainer_state.json and cannot resume.
    cks = list_checkpoints(checkpoint_root(args.out))
    valid_cks = [p for p in cks if (p / "trainer_state.json").is_file()]
    if len(valid_cks) != len(cks):
        print(f"resume: skipping {len(cks) - len(valid_cks)} incomplete "
              "checkpoint(s) without trainer_state.json", flush=True)
    resume = str(args.resume) if args.resume is not None else (
        str(valid_cks[-1]) if valid_cks else None)
    if resume and not Path(resume).exists():
        raise SystemExit(f"resume checkpoint not found: {resume}")
    print(f"checkpoint: save every {args.save_steps} steps, keep "
          f"{args.keep_checkpoints}, resume={resume or 'OFF'}")
    trainer = Trainer(
        model=model, args=targs, train_dataset=Records(train),
        data_collator=collate,
        callbacks=[CheckpointMirror(args.out, args.keep_checkpoints,
                                    args.progress_every)],
    )
    trainer.train(resume_from_checkpoint=resume)

    args.out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.out)
    tok.save_pretrained(args.out)
    (args.out / "train_config.json").write_text(
        json.dumps(cfg, indent=2), encoding="utf-8")
    status = publish_adapter(None, args.out, int(trainer.state.global_step),
                             getattr(trainer.state, "epoch", None), done=True)
    print(f"adapter saved -> {args.out} (status: {status['status']})", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
