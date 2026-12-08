"""Read a generated PatternModel*.mqh back into Python for offline replay.

This does NOT modify or retrain the frozen model. It parses the static arrays
emitted by research.export_mql5 and reproduces PatternPredict() exactly using
the already-verified reference implementation.

The baseline header must hash to 52cb3372828cca11; load_model() enforces this.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

try:
    from . import config as C
    from .export_mql5 import _model_hash, python_predict
except ImportError:  # pragma: no cover - direct script use
    import config as C  # type: ignore[no-redef]
    from export_mql5 import _model_hash, python_predict  # type: ignore[no-redef]

BASELINE_HASH = "52cb3372828cca11"

_INT_ARRAYS = ("NODES", "LEFT", "RIGHT", "FEATURE")
_DOUBLE_ARRAYS = ("SPLIT", "VALUE")
_NUM_RE = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _define_int(text: str, name: str) -> int:
    m = re.search(rf"#define\s+{name}\s+(\d+)", text)
    if not m:
        raise ValueError(f"missing #define {name}")
    return int(m.group(1))


def _static_double(text: str, name: str) -> float:
    m = re.search(rf"static const double\s+{name}\s*=\s*([-+0-9.eE]+)\s*;", text)
    if not m:
        raise ValueError(f"missing static const double {name}")
    return float(m.group(1))


def _array(text: str, name: str, *, as_int: bool) -> np.ndarray:
    m = re.search(
        rf"static const (?:int|double)\s+{name}\s*\[[^\]]+\]\s*=\s*\{{(.*?)\}};",
        text, re.S,
    )
    if not m:
        raise ValueError(f"missing array {name}")
    vals = [_NUM_RE.match(tok).group(0)
            for tok in (t.strip() for t in m.group(1).split(","))
            if tok]
    out = np.asarray([int(float(v)) for v in vals] if as_int
                     else [float(v) for v in vals])
    return out


def load_model(path: Path | None = None, *,
               expected_hash: str = BASELINE_HASH) -> dict:
    """Parse a generated .mqh into the array dict used by python_predict()."""
    path = Path(path) if path else C.INCLUDE_DIR / "PatternModel.mqh"
    text = _read_text(path)

    a = {
        "n_trees": _define_int(text, "PM_N_TREES"),
        "max_nodes": _define_int(text, "PM_MAX_NODES"),
    }
    for name in _INT_ARRAYS:
        a[name.lower()] = _array(text, "PM_" + name, as_int=True)
    for name in _DOUBLE_ARRAYS:
        a[name.lower()] = _array(text, "PM_" + name, as_int=False)

    expected_size = a["n_trees"] * a["max_nodes"]
    for key in ("nodes", "left", "right", "feature", "split", "value"):
        if len(a[key]) != expected_size:
            raise ValueError(f"{key}: expected {expected_size} values, got {len(a[key])}")

    init = _static_double(text, "PM_INIT")
    lr = _static_double(text, "PM_LEARNING_RATE")
    digest = _model_hash(a, init, lr)
    if digest != expected_hash:
        raise ValueError(
            f"model hash mismatch: parsed {digest}, expected {expected_hash}. "
            "Refusing to replay a non-frozen model."
        )
    return {"arrays": a, "init": init, "lr": lr, "hash": digest, "path": str(path)}


def predict(model: dict, features: np.ndarray) -> float:
    """P(up) for one 12-feature vector, identical to MQL5 PatternPredict()."""
    x = np.asarray(features, dtype=np.float64).reshape(1, -1)
    return float(python_predict(model["arrays"], model["init"],
                                model["lr"], x)[0])


def selftest() -> int:
    m = load_model()
    assert m["hash"] == BASELINE_HASH
    x = np.zeros(C.N_FEATURES, dtype=np.float64)
    p = predict(m, x)
    assert 0.0 <= p <= 1.0
    print(f"MQH MODEL SELFTEST PASS: hash={m['hash']} trees={m['arrays']['n_trees']} "
          f"nodes/tree={m['arrays']['max_nodes']} p(zeros)={p:.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(selftest())
