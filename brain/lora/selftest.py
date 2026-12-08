"""Offline verification of the LoRA preparation pipeline (no torch needed)."""
from __future__ import annotations

import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from ..config import LABELS_CSV
from . import colab_train
from .build_dataset import build
from .train_lora import list_checkpoints as local_list_checkpoints
from .train_lora import main as train_main
from .train_lora import publish_adapter as local_publish_adapter


def test_dataset() -> None:
    if not LABELS_CSV.exists():
        print("  LoRA dataset test SKIPPED (no labels CSV)")
        return
    with tempfile.TemporaryDirectory() as td:
        a = Path(td) / "a"
        b = Path(td) / "b"
        m1 = build(out_dir=a)
        m2 = build(out_dir=b)
        n_train, n_eval = m1["rows"]["train"], m1["rows"]["eval"]
        assert n_train + n_eval == 448, m1["rows"]
        assert m1["train_last_time"] <= m1["eval_first_time"]
        assert m1["actual_in_prompt"] is False
        assert (a / "train.jsonl").read_bytes() == (b / "train.jsonl").read_bytes()
        assert {k: v for k, v in m1.items() if k != "files"} == \
               {k: v for k, v in m2.items() if k != "files"}

        all_rows = []
        for name in ("train", "eval"):
            lines = (a / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
            assert len(lines) == m1["rows"][name]
            for line in lines:
                rec = json.loads(line)
                msgs = rec["messages"]
                assert [m["role"] for m in msgs] == ["user", "assistant"]
                prompt = msgs[0]["content"]
                assert "__TITLE__" not in prompt and "__ACTUAL__" not in prompt
                assert "actual: NA" in prompt, "actual must be blanked for deployment fidelity"
                assert rec["meta"]["actual"] is None
                target = json.loads(msgs[1]["content"])
                assert set(target) == {"score", "bias", "confidence", "rationale"}
                assert -1.0 <= target["score"] <= 1.0
                assert 0.0 <= target["confidence"] <= 1.0
                assert target["bias"] in ("gold_up", "gold_down", "neutral")
                all_rows.append(rec)

        # Training must never include a later event than evaluation.
        t_train = max(r["meta"]["time"] for r in all_rows if r["meta"]["split"] == "train")
        t_eval = min(r["meta"]["time"] for r in all_rows if r["meta"]["split"] == "eval")
        assert t_train <= t_eval
    print("  LoRA dataset build (split/leakage/schema/determinism): OK")


def test_dry_run() -> None:
    assert train_main(["--dry-run"]) == 0
    print("  LoRA training dry-run without torch: OK")


def test_checkpoints() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for n in (10, 30, 20):
            (root / f"checkpoint-{n}").mkdir()
        (root / "checkpoint-bad").mkdir()
        (root / "not-a-checkpoint").mkdir()
        expected = ["checkpoint-10", "checkpoint-20", "checkpoint-30"]
        assert [p.name for p in colab_train.list_checkpoints(root)] == expected
        assert [p.name for p in local_list_checkpoints(root)] == expected

        ck = root / "checkpoint-30"
        (ck / "adapter_model.safetensors").write_bytes(b"fake-weights")
        (ck / "adapter_config.json").write_text("{}", encoding="utf-8")

        out = root / "out"
        (out / "adapter").mkdir(parents=True)
        (out / "adapter" / "tokenizer.json").write_text("{}", encoding="utf-8")
        st = colab_train.publish_adapter(ck, out, 30, epoch=1.5)
        assert st["step"] == 30 and st["status"].startswith("CHECKPOINT")
        assert (out / "adapter" / "adapter_model.safetensors").read_bytes() == b"fake-weights"
        with zipfile.ZipFile(out / "adapter.zip") as z:
            names = set(z.namelist())
        assert "adapter_model.safetensors" in names and "tokenizer.json" in names
        done = colab_train.publish_adapter(None, out, 120, done=True)
        assert done["status"] == "COMPLETE"

        # Local helper must NOT package the resumable trainer/ tree.
        lo = root / "localout"
        (lo / "trainer" / "checkpoint-1").mkdir(parents=True)
        local_publish_adapter(ck, lo, 30, done=True)
        with zipfile.ZipFile(lo / "adapter.zip") as z:
            assert not any(n.startswith("trainer/") for n in z.namelist())

        # Drive restore: newest Drive checkpoint is copied back into /content.
        drive = root / "drive"
        shutil.copytree(ck, drive / "checkpoint-30")
        old_out, old_drive = colab_train.OUT, colab_train.DRIVE
        try:
            colab_train.OUT = out
            colab_train.DRIVE = drive
            restored = colab_train.restore_from_drive()
            assert restored == out / "trainer" / "checkpoint-30"
            assert (restored / "adapter_config.json").exists()
        finally:
            colab_train.OUT, colab_train.DRIVE = old_out, old_drive
    print("  LoRA checkpoint (ordering/publish/restore): OK")


def test_input_resolution() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "sub").mkdir()
        (root / "sub" / "train.jsonl").write_text("{}", encoding="utf-8")
        old_drive = colab_train.DRIVE
        try:
            colab_train.DRIVE = root
            direct = root / "sub" / "train.jsonl"
            assert colab_train.resolve_input(direct, "train.jsonl") == direct
            found = colab_train.resolve_input(Path("/missing/train.jsonl"), "train.jsonl")
            assert found == direct
            missing = Path("/missing/news_labels.csv")
            assert colab_train.resolve_input(missing, "news_labels.csv",
                                             required=False) == missing
        finally:
            colab_train.DRIVE = old_drive
    print("  LoRA input resolution (search/optional): OK")


def main() -> int:
    print("brain/lora selftest:")
    test_dataset()
    test_input_resolution()
    test_checkpoints()
    test_dry_run()
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
