"""Self-contained QLoRA train + eval for a free Colab T4 GPU.

Upload this file plus train.jsonl, eval.jsonl and (optionally) news_labels.csv
to /content in Colab, then run:  %run colab_train.py

Only small files are uploaded/downloaded, so this works on slow local internet.

CHECKPOINT / DISCONNECT SAFETY
------------------------------
* Trainer writes a LoRA checkpoint every LORA_SAVE_STEPS optimizer steps.
* Every checkpoint is mirrored to a stable /content/lora_self/adapter.zip plus
  checkpoint_status.json, so a partial adapter can be downloaded at any time.
* Set LORA_DRIVE=/content/drive/MyDrive/<dir> (mount Drive in the notebook) to
  also copy checkpoints to Google Drive. If Colab recycles the runtime (which
  wipes /content), rerun the upload + training cells: the newest checkpoint is
  restored automatically and training RESUMES instead of starting over.
* Normal completion writes status COMPLETE plus the full evaluation report.

Output: /content/lora_self/{adapter/, adapter.zip, checkpoint_status.json,
                            eval_report.json, predictions.json}
"""
from __future__ import annotations

import csv
import inspect
import json
import os
import shutil
import time
import zipfile
from pathlib import Path

TRAIN = Path(os.environ.get("LORA_TRAIN", "/content/train.jsonl"))
EVAL = Path(os.environ.get("LORA_EVAL", "/content/eval.jsonl"))
LABELS = Path(os.environ.get("LORA_LABELS", "/content/news_labels.csv"))
BASE = os.environ.get("LORA_BASE", "Qwen/Qwen2.5-1.5B-Instruct")
OUT = Path(os.environ.get("LORA_OUT", "/content/lora_self"))
DRIVE = Path(os.environ["LORA_DRIVE"]) if os.environ.get("LORA_DRIVE") else None
EPOCHS = float(os.environ.get("LORA_EPOCHS", "3"))
LR = float(os.environ.get("LORA_LR", "1e-4"))
MAX_LEN = int(os.environ.get("LORA_MAX_LEN", "1536"))
SAVE_STEPS = int(os.environ.get("LORA_SAVE_STEPS", "20"))
KEEP_CKPTS = int(os.environ.get("LORA_KEEP_CKPTS", "3"))
# "4bit" (QLoRA, needs bitsandbytes) or "none" (fp16/bf16 LoRA, no bitsandbytes).
# Fallback for hosts where bitsandbytes cannot be installed/imported.
QUANT = os.environ.get("LORA_QUANT", "4bit").lower()
NEUTRAL = 0.05
CK_PREFIX = "checkpoint-"


# ---------------------------------------------------------------- checkpoints
def checkpoint_root(out: Path | None = None) -> Path:
    """Resolve OUT at call time so env overrides / tests are honoured."""
    return (out if out is not None else OUT) / "trainer"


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


def sync_to_drive(checkpoint: Path, keep: int = KEEP_CKPTS) -> None:
    """Best-effort mirror of one checkpoint to Drive; never fatal to training."""
    if DRIVE is None:
        return
    try:
        DRIVE.mkdir(parents=True, exist_ok=True)
        dst = DRIVE / checkpoint.name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(checkpoint, dst)
        for old in list_checkpoints(DRIVE)[:-keep]:
            shutil.rmtree(old, ignore_errors=True)
        print(f"[checkpoint] Drive mirror -> {dst}", flush=True)
    except Exception as exc:  # quota / auth failures must not kill training
        print(f"[checkpoint] Drive mirror failed (continuing): {exc}", flush=True)


def restore_from_drive() -> Path | None:
    """Copy the newest Drive checkpoint into /content after a runtime recycle."""
    if DRIVE is None:
        return None
    cks = list_checkpoints(DRIVE)
    if not cks:
        return None
    latest = cks[-1]
    local = checkpoint_root() / latest.name
    try:
        local.mkdir(parents=True, exist_ok=True)
        shutil.copytree(latest, local, dirs_exist_ok=True)
        print(f"[checkpoint] restored {latest.name} from Drive", flush=True)
        return local
    except Exception as exc:
        print(f"[checkpoint] Drive restore failed (starting fresh): {exc}", flush=True)
        return None


def resolve_input(path: Path, name: str, required: bool = True) -> Path:
    """Locate an input file; search /content and Drive after a runtime recycle."""
    if path.exists():
        return path
    roots = [Path("/content"),
             Path("/content/drive/MyDrive/lora_self_checkpoints/inputs")]
    if DRIVE is not None:
        roots += [DRIVE / "inputs", DRIVE]
    for root in roots:
        if not root.exists():
            continue
        for pattern in (name, f"*/{name}", f"*/*/{name}"):
            for p in root.glob(pattern):
                if p.is_file():
                    print(f"[input] {name} found at {p}", flush=True)
                    return p
    if not required:
        return path
    listing = sorted(p.name for p in Path("/content").iterdir())[:25]
    raise SystemExit(
        f"MISSING INPUT: {name} (expected {path}).\n"
        "Run the notebook upload cell first, or re-upload after a runtime recycle.\n"
        f"Files currently in /content: {listing}"
    )


def publish_adapter(checkpoint: Path | None, out: Path, step: int,
                    epoch=None, done: bool = False) -> dict:
    """Atomically refresh the stable adapter.zip + checkpoint_status.json."""
    dst = out / "adapter"
    dst.mkdir(parents=True, exist_ok=True)
    if checkpoint is not None:
        for name in ("adapter_model.safetensors", "adapter_model.bin",
                     "adapter_config.json"):
            src = checkpoint / name
            if src.exists():
                shutil.copy2(src, dst / name)
    tmp = out / "adapter.zip.tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(dst.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(dst))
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


# ----------------------------------------------------------------- utilities
def make_train_args(TrainingArguments, **kwargs):
    """Keep only kwargs supported by the installed transformers version."""
    params = inspect.signature(TrainingArguments.__init__).parameters
    supported = {k: v for k, v in kwargs.items() if k in params}
    dropped = sorted(set(kwargs) - set(supported))
    if dropped:
        print(f"TrainingArguments: dropping unsupported args {dropped}", flush=True)
    if "warmup_ratio" not in params and "warmup_steps" in params and "warmup_ratio" in kwargs:
        supported["warmup_steps"] = 2
    return TrainingArguments(**supported)


def load(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def auc(scores, labels):
    pairs = sorted(zip(scores, labels))
    npos, nneg = sum(labels), len(labels) - sum(labels)
    if not npos or not nneg:
        return None
    rank_sum, i = 0.0, 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            if pairs[k][1] == 1:
                rank_sum += avg
        i = j + 1
    return (rank_sum - npos * (npos + 1) / 2) / (npos * nneg)


def metrics(scores, ups):
    usable = [(s, u) for s, u in zip(scores, ups) if abs(s) >= NEUTRAL]
    acc = sum(1 for s, u in usable if (s > 0) == (u == 1)) / len(usable) if usable else None
    a = auc(scores, ups)
    return {
        "n": len(scores),
        "coverage": round(len(usable) / len(scores), 4) if scores else None,
        "accuracy": round(acc, 4) if acc is not None else None,
        "auc": round(a, 4) if a is not None else None,
    }


def heur_score(meta):
    """Port of brain/heuristic.py with actual=None (deployment-faithful)."""
    title = (meta.get("title") or "").lower()
    p = 1 if any(w in title for w in
                 ("unemploy", "jobless", "claims", "deficit", "budget", "trade balance")) else -1
    fc = meta.get("forecast") or 0.0
    prev = meta.get("prev") or 0.0
    surprise = fc - prev
    if abs(surprise) < 1e-12:
        return 0.0
    impact = 1.0 if meta.get("impact", 0) >= 2 else 0.6 if meta["impact"] >= 1 else 0.3
    return max(-1.0, min(1.0, p * (1 if surprise > 0 else -1) * impact * 0.5))


def parse_score(text):
    s = text.strip()
    if s.startswith("```"):
        s = s.split("```", 2)[1]
        if s.lstrip().startswith("json"):
            s = s.lstrip()[4:]
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b <= a:
        return 0.0
    return max(-1.0, min(1.0, float(json.loads(s[a:b + 1]).get("score", 0.0))))


# ---------------------------------------------------------------------- main
def main():
    import torch
    from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
                              Trainer, TrainerCallback, TrainingArguments)
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

    class CheckpointMirror(TrainerCallback):
        """After every Trainer checkpoint, refresh the downloadable adapter."""

        def __init__(self, out, keep):
            self.out, self.keep = out, keep

        def on_save(self, args, state, control, **kwargs):
            step = int(getattr(state, "global_step", 0) or 0)
            ck = checkpoint_root(self.out) / f"{CK_PREFIX}{step}"
            if not ck.exists():
                return control
            print(f"[checkpoint] step={step}: model checkpoint written, "
                  "publishing adapter.zip", flush=True)
            st = publish_adapter(ck, self.out, step, getattr(state, "epoch", None))
            sync_to_drive(ck, self.keep)
            print(f"[checkpoint] step={step}: adapter.zip ready ({st['status']}) "
                  "- resuming training", flush=True)
            return control

    train_path = resolve_input(TRAIN, "train.jsonl")
    eval_path = resolve_input(EVAL, "eval.jsonl")
    labels_path = resolve_input(LABELS, "news_labels.csv", required=False)
    train, ev = load(train_path), load(eval_path)
    print(f"train={len(train)} eval={len(ev)} cuda={torch.cuda.is_available()}", flush=True)
    print(f"[checkpoint] save every {SAVE_STEPS} steps, keep {KEEP_CKPTS}, "
          f"drive={DRIVE or 'OFF'}", flush=True)
    use_bf16 = bool(torch.cuda.is_available() and torch.cuda.is_bf16_supported())
    dtype = torch.bfloat16 if use_bf16 else torch.float16
    tok = AutoTokenizer.from_pretrained(BASE)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    lora_cfg = LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"],
    )
    if QUANT == "none":
        print("[quant] LORA_QUANT=none -> fp16/bf16 LoRA, no bitsandbytes", flush=True)
        model = AutoModelForCausalLM.from_pretrained(BASE, dtype=dtype,
                                                     device_map="auto")
        model.config.use_cache = False
        model.enable_input_require_grads()
        model = get_peft_model(model, lora_cfg)
    else:
        qcfg = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=dtype, bnb_4bit_use_double_quant=True,
        )
        model = AutoModelForCausalLM.from_pretrained(BASE, quantization_config=qcfg,
                                                     device_map="auto")
        model.config.use_cache = False
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
        model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()

    def encode(rec):
        head = tok.apply_chat_template([{"role": "user", "content": rec["messages"][0]["content"]}],
                                       tokenize=False, add_generation_prompt=True)
        h = tok(head, add_special_tokens=False)["input_ids"]
        t = tok(rec["messages"][1]["content"], add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
        return {"input_ids": (h + t)[:MAX_LEN], "labels": ([-100] * len(h) + t)[:MAX_LEN]}

    def collate(batch):
        w = max(len(x["input_ids"]) for x in batch)
        return {
            "input_ids": torch.tensor([x["input_ids"] + [tok.pad_token_id] * (w - len(x["input_ids"])) for x in batch]),
            "labels": torch.tensor([x["labels"] + [-100] * (w - len(x["labels"])) for x in batch]),
            "attention_mask": torch.tensor([[1] * len(x["input_ids"]) + [0] * (w - len(x["input_ids"])) for x in batch]),
        }

    from torch.utils.data import Dataset

    class DS(Dataset):
        def __init__(self, rows): self.rows = [encode(r) for r in rows]
        def __len__(self): return len(self.rows)
        def __getitem__(self, i): return self.rows[i]

    OUT.mkdir(parents=True, exist_ok=True)
    # Keep tokenizer files in the stable zip from the very first checkpoint.
    tok.save_pretrained(OUT / "adapter")

    # Resume from newest COMPLETE local checkpoint, else restore the newest Drive
    # one. An interrupted checkpoint lacks trainer_state.json and cannot resume.
    local_cks = [p for p in list_checkpoints(checkpoint_root(OUT))
                 if (p / "trainer_state.json").is_file()]
    resume = str(local_cks[-1]) if local_cks else None
    if resume is None:
        restored = restore_from_drive()
        if restored is not None:
            resume = str(restored)
    print(f"[checkpoint] resuming from {resume}" if resume else
          "[checkpoint] no checkpoint found - fresh start", flush=True)

    args = make_train_args(
        TrainingArguments,
        output_dir=str(checkpoint_root(OUT)), num_train_epochs=EPOCHS, learning_rate=LR,
        per_device_train_batch_size=1, gradient_accumulation_steps=8,
        lr_scheduler_type="cosine", warmup_ratio=0.03, logging_steps=10,
        save_strategy="steps", save_steps=SAVE_STEPS, save_total_limit=KEEP_CKPTS,
        save_safetensors=True, bf16=use_bf16, fp16=not use_bf16,
        # Model-only checkpoints avoid the optimizer/scheduler save stall seen on
        # the Windows local run; trainer_state.json is still written for resume.
        save_only_model=True,
        gradient_checkpointing=True,
        optim=("paged_adamw_8bit" if QUANT != "none" else "adamw_torch"),
        report_to=[], seed=42,
    )
    trainer = Trainer(model=model, args=args, train_dataset=DS(train),
                      data_collator=collate,
                      callbacks=[CheckpointMirror(OUT, KEEP_CKPTS)])
    trainer.train(resume_from_checkpoint=resume)

    # Final weights + status (checkpoint=None: zip holds the fully trained adapter).
    model.save_pretrained(OUT / "adapter")
    tok.save_pretrained(OUT / "adapter")
    status = publish_adapter(None, OUT, int(trainer.state.global_step),
                             getattr(trainer.state, "epoch", None), done=True)
    final_cks = list_checkpoints(checkpoint_root(OUT))
    if final_cks:
        sync_to_drive(final_cks[-1], KEEP_CKPTS)
    print(f"[checkpoint] COMPLETE step={status['step']}", flush=True)

    # Held-out evaluation: LoRA vs the deterministic heuristic, both horizons.
    labels = {}
    if labels_path.exists():
        with labels_path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                labels[r["time"]] = {"4h": int(r["up_4h"]), "24h": int(r["up_24h"])}
    lora, heur, preds = [], [], []
    model.eval()
    for row in ev:
        ids = tok.apply_chat_template([{"role": "user", "content": row["messages"][0]["content"]}],
                                       tokenize=True, add_generation_prompt=True,
                                       return_tensors="pt").to(model.device)
        with torch.inference_mode():
            gen = model.generate(**ids, max_new_tokens=128, do_sample=False,
                                 pad_token_id=tok.pad_token_id)
        score = parse_score(tok.decode(gen[0][ids.input_ids.shape[1]:], skip_special_tokens=True))
        meta = row["meta"]
        lora.append(score)
        heur.append(heur_score(meta))
        preds.append({"event_key": meta["event_key"], "time": meta["time"], "score": score})
    up4 = [labels.get(str(r["meta"]["time"]), {}).get("4h", r["meta"].get("up", 0)) for r in ev]
    up24 = [labels.get(str(r["meta"]["time"]), {}).get("24h", r["meta"].get("up", 0)) for r in ev]
    report = {
        "kind": "event-level research (NOT an EA backtest / no equity curve)",
        "status": "EXPERIMENTAL - not adopted, not promoted",
        "base": BASE, "n_events": len(ev),
        "checkpoint_status": status,
        "results": {
            "lora": {"4h": metrics(lora, up4), "24h": metrics(lora, up24)},
            "heuristic": {"4h": metrics(heur, up4), "24h": metrics(heur, up24)},
        },
    }
    (OUT / "eval_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (OUT / "predictions.json").write_text(json.dumps(preds, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    print(f"OUTPUT -> {OUT}", flush=True)


if __name__ == "__main__":
    main()
