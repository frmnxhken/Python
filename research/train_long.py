"""Train the dedicated LONG core model (Phase B).

This is a separate candidate from the frozen baseline. It uses the SAME 12
features and the M30/H1/D1/W1 voters, but its own 24h up-move labels and its
own export header (PatternModelLong.mqh -> PatternPredictLong()).

Promotion gate: train -> DumpFeaturesLong.mq5 -> research.parity_long PASS ->
walk-forward/OOS backtest -> only then load it in the EA. The baseline
PatternModel.mqh is never written by this module.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

try:                                    # package import or Colab flat import
    from . import config as C
    from . import data as D
    from . import export_mql5 as EX
    from . import features as F
    from . import labels as L
    from . import labels_long as LL
    from . import train as T
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]
    import data as D                    # type: ignore[no-redef]
    import export_mql5 as EX            # type: ignore[no-redef]
    import features as F                # type: ignore[no-redef]
    import labels as L                  # type: ignore[no-redef]
    import labels_long as LL            # type: ignore[no-redef]
    import train as T                   # type: ignore[no-redef]


def build_long_dataset(symbol: str = C.SYMBOL,
                       max_per_tf: int | None = None,
                       seed: int = C.SEED):
    """Pool M30/H1/D1/W1 with the dedicated long labels."""
    max_per_tf = max_per_tf or C.COLAB_MAX_SAMPLES_PER_TF
    rng = np.random.default_rng(seed)
    xs, ys, ts, tfnames = [], [], [], []
    reference = D.load(symbol, "M30")

    for tf in C.TIMEFRAMES_LONG:
        rates = D.load(symbol, tf)
        x, times = F.features_for_rates(rates)
        decision_times = times + C.tf_seconds(tf)
        y = LL.make_long_labels(rates, reference=reference,
                                decision_times=decision_times)
        if len(y) != len(x):
            raise RuntimeError(f"label/feature length mismatch on {tf}: "
                               f"{len(y)} vs {len(x)}")

        lo = int(reference["time"][0])
        hi = int(reference["time"][-1]) - C.LONG_LABEL_HORIZON_HOURS * 3600
        covered = (decision_times >= lo) & (decision_times <= hi)
        x, y, decision_times = x[covered], y[covered], decision_times[covered]
        if len(y) == 0:
            print(f"  {tf:>3}: no samples with a complete label window (skipped)")
            continue

        keep = np.arange(len(x))
        if len(x) > max_per_tf:
            keep = np.sort(rng.choice(len(x), size=max_per_tf, replace=False))
        xs.append(x[keep])
        ys.append(y[keep])
        ts.append(decision_times[keep])
        tfnames.append(np.full(len(keep), tf))
        print(f"  {tf:>3}: {len(keep):>5} usable  (up rate {y[keep].mean():.3f})")

    if not xs:
        raise RuntimeError("No long-model samples. Download more MT5 history "
                           "(research.data --download --only M30 H1 D1).")
    return (np.vstack(xs), np.concatenate(ys),
            np.concatenate(ts), np.concatenate(tfnames))


def _buy_vote_report(p: np.ndarray) -> dict:
    """Will the long model actually fire BUY votes at the configured cutoff?"""
    cut = C.LONG_BUY_THRESHOLD
    buys = int((p > cut).sum())
    print(f"  BUY votes @ P(up)>{cut:.2f}: {buys:>5} / {len(p)} "
          f"({100.0 * buys / max(1, len(p)):.2f}%)")
    if buys == 0:
        print("  WARNING: zero BUY votes - lower LONG_BUY_THRESHOLD or collect "
              "more history before promoting this model.")
    return {"buy_votes": buys, "cutoff": cut}


def train(symbol: str = C.SYMBOL, quick: bool = True,
          walk_forward: bool = True, export_path: Path | None = None,
          max_per_tf: int | None = None) -> dict:
    started = time.time()
    print("Building LONG dataset (dedicated 24h up-move labels)...")
    X, y, times, tfs = build_long_dataset(symbol, max_per_tf)
    print(f"Total samples: {len(y)}  up rate {y.mean():.4f}")

    train_idx, valid_idx = L.time_split(times, purge_hours=LL.long_purge_hours())
    if len(valid_idx) < 100 or len(train_idx) < 100:
        rng = np.random.default_rng(C.SEED)
        perm = rng.permutation(len(y))
        train_idx = perm[:int(len(perm) * .75)]
        valid_idx = perm[int(len(perm) * .75):]
        print("  (time split too small -> random split for smoke test)")

    model = T._model(quick)
    model.fit(X[train_idx], y[train_idx])
    T._metrics("long GBM(holdout)", model, X[valid_idx], y[valid_idx])
    p = model.predict_proba(X[valid_idx])[:, 1]
    vote_info = _buy_vote_report(p)

    final = T._model(quick)
    final.fit(X, y)
    diff = EX.verify(final, y, X[:min(2000, len(X))])

    folds = C.COLAB_FOLDS if quick else C.WALK_FORWARD_FOLDS
    fold_auc = []
    if walk_forward:
        for fold, tr, va in L.purged_folds(
                times, folds=folds, purge_hours=LL.long_purge_hours()):
            if len(va) < 50 or len(tr) < 200:
                continue
            fm = T._model(quick)
            fm.fit(X[tr], y[tr])
            pv = fm.predict_proba(X[va])[:, 1]
            auc = float(roc_auc_score(y[va], pv))
            fold_auc.append(auc)
            print(f"  walk-forward fold {fold}: n={len(va)} auc={auc:.4f}")

    info = EX.export(final, y, export_path, {
        "symbol": symbol,
        "model_role": "long_core",
        "mode": "colab-quick" if quick else "full",
        "samples": int(len(y)),
        "up_rate": float(y.mean()),
        "holdout_auc": float(roc_auc_score(y[valid_idx], p)),
        "walk_forward_auc": fold_auc,
        "buy_votes": vote_info,
        "thresholds": {"buy": C.LONG_BUY_THRESHOLD,
                       "sell": C.LONG_SELL_THRESHOLD},
        "train_seconds": round(time.time() - started, 1),
        "export_check_max_diff": diff,
        "timeframes": list(C.TIMEFRAMES_LONG),
    }, spec=EX.LONG)

    C.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    import joblib
    joblib.dump(final, C.MODELS_DIR / "last_model_long.joblib")
    (C.MODELS_DIR / "last_train_report_long.json").write_text(
        json.dumps(info, indent=2), encoding="utf-8")
    print(f"\nExported: {info['path']}")
    print(f"Long model hash: {info['hash']}   elapsed: {info['train_seconds']}s")
    return info


def run_colab_long(upload_folder: str = "/content/research",
                   symbol: str = C.SYMBOL, walk_forward: bool = True) -> dict:
    """Entry point used by research/ColabTrainLong.ipynb."""
    C.DATA_DIR = Path(upload_folder) / "data"
    C.MODELS_DIR = Path(upload_folder) / "models"
    C.INCLUDE_DIR = Path(upload_folder) / "include"
    return train(symbol=symbol, quick=True, walk_forward=walk_forward,
                 export_path=C.INCLUDE_DIR / C.MODEL_LONG_FILE)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--no-walk", action="store_true")
    ap.add_argument("--symbol", default=C.SYMBOL)
    ap.add_argument("--max-per-tf", type=int, default=None)
    ap.add_argument("--export", type=Path, default=None)
    args = ap.parse_args()
    train(symbol=args.symbol, quick=not args.full,
          walk_forward=not args.no_walk, export_path=args.export,
          max_per_tf=args.max_per_tf)
