"""Translate a fitted sklearn GradientBoostingClassifier into pure MQL5.

The generated Include/*.mqh files contain only static arrays and a sigmoid, so
the EA runs identically in the Strategy Tester, optimization, walk-forward and
live -- no DLLs, ONNX or Python at test time.

Phase B generates THREE independent headers that are included by the same EA:

  PatternModel.mqh       baseline SELL model  (frozen, hash 52cb3372828cca11)
  PatternModelLong.mqh   dedicated long-core model
  PatternModelScalp.mqh  M5 scalp model (both directions)

Each header uses a unique macro prefix + function names (see ModelSpec) so they
cannot collide. The baseline naming contract is unchanged by this module.
"""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier

try:                                    # works as a package and in Google Colab
    from . import config as C
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]


@dataclass(frozen=True)
class ModelSpec:
    """Naming contract for one generated model header.

    prefix     macro prefix inside the .mqh (PM_, PML_, PMS_)
    guard      include guard, must be unique
    predict_fn P(up) function name
    hash_fn    hash accessor name
    count_fn   feature-count accessor name
    filename   generated file inside MQL5/Include/
    meta_name  metadata file inside research/models/
    label      short human name used in the generated comment
    """

    prefix: str = "PM"
    guard: str = "PATTERNMODEL_MQH"
    predict_fn: str = "PatternPredict"
    hash_fn: str = "PatternModelHash"
    count_fn: str = "PatternFeatureCount"
    filename: str = "PatternModel.mqh"
    meta_name: str = "last_export.json"
    label: str = "PatternModel"
    stub_hash: str = "STUB_NEUTRAL"


# The baseline spec is deliberately identical to the pre-Phase-B generator.
BASE = ModelSpec()
LONG = ModelSpec(
    prefix="PML", guard="PATTERNMODELLONG_MQH",
    predict_fn="PatternPredictLong", hash_fn="PatternModelHashLong",
    count_fn="PatternLongFeatureCount", filename=C.MODEL_LONG_FILE,
    meta_name="last_export_long.json", label="PatternModelLong",
    stub_hash="STUB_NEUTRAL_LONG",
)
SCALP = ModelSpec(
    prefix="PMS", guard="PATTERNMODELSCALP_MQH",
    predict_fn="PatternPredictScalp", hash_fn="PatternModelHashScalp",
    count_fn="PatternScalpFeatureCount", filename=C.MODEL_SCALP_FILE,
    meta_name="last_export_scalp.json", label="PatternModelScalp",
    stub_hash="STUB_NEUTRAL_SCALP",
)

SPECS = {"base": BASE, "long": LONG, "scalp": SCALP}


def _num(x) -> str:
    """17-significant-digit float literal that the MQL5 compiler accepts."""
    x = float(x)
    if not np.isfinite(x):
        raise ValueError("non-finite value in model")
    return format(x, ".17g")


def tree_arrays(model: GradientBoostingClassifier):
    """Flatten sklearn's trees into padded, MQL5-friendly arrays."""
    trees = [est[0].tree_ for est in model.estimators_]
    max_nodes = max(t.node_count for t in trees)
    n_trees = len(trees)
    total = n_trees * max_nodes

    nodes = np.zeros(total, dtype=np.int32)
    left = np.full(total, -1, dtype=np.int32)
    right = np.full(total, -1, dtype=np.int32)
    feature = np.full(total, -1, dtype=np.int32)
    split = np.zeros(total, dtype=np.float64)
    value = np.zeros(total, dtype=np.float64)

    for t, tree in enumerate(trees):
        base = t * max_nodes
        nodes[base:base + tree.node_count] = tree.node_count
        for j in range(tree.node_count):
            k = base + j
            if tree.feature[j] >= 0:
                feature[k] = int(tree.feature[j])
                left[k] = int(tree.children_left[j])
                right[k] = int(tree.children_right[j])
                split[k] = float(tree.threshold[j])
            else:
                value[k] = float(tree.value[j, 0, 0])

    return {"n_trees": n_trees, "max_nodes": max_nodes, "nodes": nodes,
            "left": left, "right": right, "feature": feature,
            "split": split, "value": value}


def initial_log_odds(model: GradientBoostingClassifier, y) -> float:
    """sklearn seeds log-loss boosting with log(p1 / p0)."""
    y = np.asarray(y)
    classes = list(model.classes_)
    if classes != [0, 1]:
        raise ValueError("expected binary model with classes [0, 1]")
    p = float(np.mean(y == 1))
    p = min(max(p, 1e-9), 1.0 - 1e-9)
    return float(np.log(p / (1.0 - p)))


def _fmt_int_array(name: str, values, prefix: str = "PM") -> str:
    rows = [f"static const int {name}[{prefix}_ARRAY_SIZE] = {{"]
    for start in range(0, len(values), 20):
        rows.append("   " + ",".join(str(int(v)) for v in values[start:start + 20]) + ",")
    rows.append("};")
    return "\n".join(rows)


def _fmt_double_array(name: str, values, prefix: str = "PM") -> str:
    rows = [f"static const double {name}[{prefix}_ARRAY_SIZE] = {{"]
    for start in range(0, len(values), 8):
        rows.append("   " + ",".join(_num(v) for v in values[start:start + 8]) + ",")
    rows.append("};")
    return "\n".join(rows)


def _model_hash(a: dict, init: float, lr: float) -> str:
    # IMPORTANT: this algorithm is unchanged - the baseline must still hash to
    # 52cb3372828cca11. Do not add spec/label data to it.
    h = hashlib.sha256()
    h.update(_num(init).encode() + b"|" + _num(lr).encode() + b"|")
    for key in ("n_trees", "max_nodes"):
        h.update(str(a[key]).encode() + b"|")
    for key in ("nodes", "left", "right", "feature"):
        h.update(a[key].astype("<i4").tobytes())
    for key in ("split", "value"):
        h.update(a[key].astype("<f8").tobytes())
    h.update("|".join(C.FEATURE_NAMES).encode())
    return h.hexdigest()[:16]


def export(model: GradientBoostingClassifier, y_train,
           path: Path | None = None, metadata: dict | None = None,
           spec: ModelSpec = BASE) -> dict:
    """Write the generated include and return a small metadata dict."""
    a = tree_arrays(model)
    init = initial_log_odds(model, y_train)
    lr = float(model.learning_rate)
    digest = _model_hash(a, init, lr)
    path = Path(path) if path else C.INCLUDE_DIR / spec.filename
    path.parent.mkdir(parents=True, exist_ok=True)

    P = spec.prefix
    meta = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "hash": digest,
        "model": spec.label,
        "n_trees": a["n_trees"],
        "max_depth_config": C.MAX_DEPTH,
        "learning_rate": lr,
        "feature_names": list(C.FEATURE_NAMES),
        "thresholds": {"buy": C.BUY_THRESHOLD, "sell": C.SELL_THRESHOLD},
        "quorum": C.QUORUM,
    }
    if metadata:
        meta.update(metadata)

    body = f"""//+------------------------------------------------------------------+
 //| {spec.filename} -- GENERATED FILE. DO NOT EDIT BY HAND.         |
 //| regenerate with the matching research.train_* module.              |
 //| model hash: {digest}                                 |
 //| trees: {a['n_trees']}   max nodes/tree: {a['max_nodes']}   LR: {_num(lr)}            |
 //| unique symbols: {P}_* / {spec.predict_fn}() / {spec.hash_fn}()       |
 //+------------------------------------------------------------------+
 #ifndef {spec.guard}
 #define {spec.guard}

 #define {P}_N_FEATURES {C.N_FEATURES}
 #define {P}_N_TREES {a['n_trees']}
 #define {P}_MAX_NODES {a['max_nodes']}
 #define {P}_ARRAY_SIZE {a['n_trees'] * a['max_nodes']}

 static const double {P}_INIT = {_num(init)};
 static const double {P}_LEARNING_RATE = {_num(lr)};

 {_fmt_int_array(P + '_NODES', a['nodes'], P)}

 {_fmt_int_array(P + '_LEFT', a['left'], P)}

 {_fmt_int_array(P + '_RIGHT', a['right'], P)}

 {_fmt_int_array(P + '_FEATURE', a['feature'], P)}

 {_fmt_double_array(P + '_SPLIT', a['split'], P)}

 {_fmt_double_array(P + '_VALUE', a['value'], P)}

 //+------------------------------------------------------------------+
 //| P(up) for one timeframe's 12-feature vector.                      |
 //+------------------------------------------------------------------+
 double {spec.predict_fn}(const double &features[])
 {{
    double score = {P}_INIT;
    for (int t = 0; t < {P}_N_TREES; t++)
    {{
       int base = t * {P}_MAX_NODES;
       int node = 0;
       int guard = 0;
       while (node >= 0 && node < {P}_MAX_NODES &&
              {P}_FEATURE[base+node] >= 0 && guard < {P}_MAX_NODES)
       {{
          int fi = {P}_FEATURE[base+node];
          if (fi < 0 || fi >= {P}_N_FEATURES) {{ node = -1; break; }}
          node = (features[fi] <= {P}_SPLIT[base+node])
                 ? {P}_LEFT[base+node] : {P}_RIGHT[base+node];
          guard++;
       }}
       if (node >= 0 && node < {P}_MAX_NODES)
          score += {P}_LEARNING_RATE * {P}_VALUE[base+node];
    }}
    if (score >  40.0) return 1.0;
    if (score < -40.0) return 0.0;
    return 1.0 / (1.0 + MathExp(-score));
 }}

 int {spec.count_fn}() {{ return {P}_N_FEATURES; }}
 string {spec.hash_fn}() {{ return "{digest}"; }}

 #endif // {spec.guard}
 //+------------------------------------------------------------------+
 """
    path.write_text(body, encoding="utf-8")
    info = {**meta, "path": str(path)}
    C.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    (C.MODELS_DIR / spec.meta_name).write_text(
        json.dumps(info, indent=2), encoding="utf-8")
    return info


def python_predict(a: dict, init: float, lr: float, X: np.ndarray) -> np.ndarray:
    """Reference implementation used to prove arrays match sklearn exactly."""
    X = np.asarray(X, dtype=np.float64)
    scores = np.full(len(X), init, dtype=np.float64)
    for t in range(a["n_trees"]):
        base = t * a["max_nodes"]
        for row in range(len(X)):
            node = 0
            while a["feature"][base + node] >= 0:
                fi = int(a["feature"][base + node])
                node = (int(a["left"][base + node])
                        if X[row, fi] <= a["split"][base + node]
                        else int(a["right"][base + node]))
            scores[row] += lr * a["value"][base + node]
    scores = np.clip(scores, -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-scores))


def verify(model: GradientBoostingClassifier, y_train, X: np.ndarray) -> float:
    """Max |P(array export) - P(sklearn)|; must be ~0 before compiling."""
    a = tree_arrays(model)
    p_arr = python_predict(a, initial_log_odds(model, y_train),
                           float(model.learning_rate), X)
    p_sklearn = model.predict_proba(X)[:, 1]
    diff = float(np.max(np.abs(p_arr - p_sklearn)))
    print(f"export verification: max |P_mql_arrays - P_sklearn| = {diff:.3e}")
    if diff > 1e-9:
        raise AssertionError("exported arrays do not reproduce the sklearn model")
    return diff


def export_stub(path: Path | None = None, spec: ModelSpec = BASE) -> dict:
    """Neutral always-abstain model so the EA compiles before real training.

    P(up) = 0.5 for every input, which is between SELL_THRESHOLD and
    BUY_THRESHOLD -> every timeframe abstains -> no trades. Phase B writes
    stubs for the long and scalp models only; the frozen baseline is never
    touched by this function.
    """
    path = Path(path) if path else C.INCLUDE_DIR / spec.filename
    P = spec.prefix
    body = f"""//+------------------------------------------------------------------+
 //| {spec.filename} -- GENERATED STUB. DO NOT EDIT BY HAND.           |
 //| Neutral placeholder: P(up) = 0.5 -> all votes abstain.            |
 //| Train with research.train_long / research.train_scalp to replace. |
 //+------------------------------------------------------------------+
 #ifndef {spec.guard}
 #define {spec.guard}
 #define {P}_N_FEATURES {C.N_FEATURES}
 #define {P}_N_TREES 1
 #define {P}_MAX_NODES 1
 static const double {P}_INIT = 0.0;
 static const double {P}_LEARNING_RATE = 0.0;
 static const int {P}_FEATURE[1] = {{-1}};
 static const double {P}_VALUE[1] = {{0.0}};
 double {spec.predict_fn}(const double &features[])
 {{
    return 0.5;
 }}
 int {spec.count_fn}() {{ return {P}_N_FEATURES; }}
 string {spec.hash_fn}() {{ return "{spec.stub_hash}"; }}
 #endif // {spec.guard}
 //+------------------------------------------------------------------+
 """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return {"path": str(path), "hash": spec.stub_hash, "n_trees": 1,
            "model": spec.label}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stub", action="store_true", help="write neutral placeholder(s)")
    ap.add_argument("--model", choices=list(SPECS) + ["phase_b"], default="base",
                    help="which header to stub. 'phase_b' = long + scalp only "
                         "(NEVER overwrites the frozen baseline)")
    args = ap.parse_args()
    if not args.stub:
        print("Use: python -m research.train[_long|_scalp]")
    elif args.model == "phase_b":
        for name in ("long", "scalp"):
            print(export_stub(spec=SPECS[name]))
    else:
        print(export_stub(spec=SPECS[args.model]))
