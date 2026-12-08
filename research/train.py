"""Train the shared pattern model on pooled M30/H1/D1/W1 samples.

Default mode is Colab-friendly: capped samples and a small tree ensemble so a
full run finishes in ~1 minute on a free CPU runtime. Use --full for a longer
local run. Output is Include/PatternModel.mqh (pure MQL5 inference).
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

try:                                    # package import or Colab flat import
    from . import config as C
    from . import data as D
    from . import export_mql5 as EX
    from . import features as F
    from . import labels as L
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]
    import data as D                    # type: ignore[no-redef]
    import export_mql5 as EX            # type: ignore[no-redef]
    import features as F                # type: ignore[no-redef]
    import labels as L                  # type: ignore[no-redef]


def build_dataset(symbol: str = C.SYMBOL, max_per_tf: int | None = None,
                  seed: int = C.SEED, balanced: bool = False):
    """Pool the four timeframes into one (X, y, time, tf) dataset.

    balanced=True samples up to max_per_tf//2 of each label per timeframe,
    so the short-only vote imbalance can be attacked at the data level
    without touching the 12 features or the 24h label definition.
    """
    max_per_tf = max_per_tf or C.COLAB_MAX_SAMPLES_PER_TF
    rng = np.random.default_rng(seed)
    xs, ys, ts, tfnames = [], [], [], []
    reference = D.load(symbol, "M30")   # all labels measured on the same fine grid

    for tf in C.TIMEFRAMES:
        rates = D.load(symbol, tf)
        x, times = F.features_for_rates(rates)
        decision_times = times + C.tf_seconds(tf)   # bar open + its duration
        y = L.make_labels(rates, reference=reference, decision_times=decision_times)
        if len(y) != len(x):
            raise RuntimeError(f"label/feature length mismatch on {tf}: {len(y)} vs {len(x)}")

        # Drop decisions whose full 24h outcome window is outside M30 history.
        lo = int(reference["time"][0])
        hi = int(reference["time"][-1]) - C.LABEL_HORIZON_HOURS * 3600
        covered = (decision_times >= lo) & (decision_times <= hi)
        x, y, decision_times = x[covered], y[covered], decision_times[covered]
        if len(y) == 0:
            print(f"  {tf:>3}: no samples with a complete label window (skipped)")
            continue

        keep = np.arange(len(x))
        if len(x) > max_per_tf or balanced:
            if balanced:
                # Stratified sampling: equal numbers of up/down labels per TF.
                cap = max_per_tf // 2
                up = np.where(y == 1)[0]
                down = np.where(y == 0)[0]
                rng.shuffle(up)
                rng.shuffle(down)
                n_up, n_down = min(len(up), cap), min(len(down), cap)
                spare = max_per_tf - n_up - n_down
                pool = (up[n_up:] if len(up) - n_up >= len(down) - n_down
                        else down[n_down:])
                extra = pool[:min(spare, len(pool))]
                keep = np.sort(np.concatenate([up[:n_up], down[:n_down], extra]))
            else:
                keep = np.sort(rng.choice(len(x), size=max_per_tf, replace=False))
        xs.append(x[keep])
        ys.append(y[keep])
        ts.append(decision_times[keep])
        tfnames.append(np.full(len(keep), tf))
        print(f"  {tf:>3}: {len(keep):>5} usable -> sampled "
              f"(win rate {y[keep].mean():.3f}{' balanced' if balanced else ''})")

    if not xs:
        raise RuntimeError("No timeframes had samples with a complete 24h label window. "
                           "Download more MT5 history (data.py --download).")
    return (np.vstack(xs), np.concatenate(ys),
            np.concatenate(ts), np.concatenate(tfnames))


def _model(quick: bool) -> GradientBoostingClassifier:
    if quick:
        return GradientBoostingClassifier(
            n_estimators=C.COLAB_N_ESTIMATORS, max_depth=C.COLAB_MAX_DEPTH,
            learning_rate=C.COLAB_LEARNING_RATE, min_samples_leaf=20,
            subsample=0.9, random_state=C.SEED)
    return GradientBoostingClassifier(
        n_estimators=C.N_ESTIMATORS, max_depth=C.MAX_DEPTH,
        learning_rate=C.LEARNING_RATE, min_samples_leaf=C.MIN_SAMPLES_LEAF,
        subsample=0.9, random_state=C.SEED)


def _metrics(name: str, model, X, y) -> None:
    p = model.predict_proba(X)[:, 1]
    print(f"  {name:<12} n={len(y):>6}  acc={accuracy_score(y, model.predict(X)):.4f}"
          f"  auc={roc_auc_score(y, p):.4f}"
          f"  pred_mean={p.mean():.3f}  actual={y.mean():.3f}")


def diagnose(symbol: str = C.SYMBOL, max_per_tf: int | None = None) -> dict:
    """Read-only imbalance report: labels, calibration and vote split.

    Used before training the challenger so we can see whether the 446 SELL /
    1 BUY bias comes from the labels, the probability calibration, or the
    thresholds. No model is exported and no files are overwritten.
    """
    print("=== DIAGNOSTICS (current data, unbiased sampling) ===")
    X, y, times, tfs = build_dataset(symbol, max_per_tf, balanced=False)
    print(f"Total samples: {len(y)}  up={int(y.sum())}  down={int(len(y)-y.sum())}  "
          f"base rate={y.mean():.4f}")

    train_idx, valid_idx = L.time_split(times)
    if len(valid_idx) < 100 or len(train_idx) < 100:
        rng = np.random.default_rng(C.SEED)
        perm = rng.permutation(len(y))
        train_idx, valid_idx = perm[:int(len(perm) * .75)], perm[int(len(perm) * .75):]
        print("  (time split too small -> random split for smoke test)")

    model = _model(True)
    model.fit(X[train_idx], y[train_idx])
    _metrics("GBM(holdout)", model, X[valid_idx], y[valid_idx])

    p = model.predict_proba(X[valid_idx])[:, 1]
    report = {"samples": int(len(y)), "base_rate": float(y.mean()),
              "holdout_auc": float(roc_auc_score(y[valid_idx], p)),
              "holdout_p_mean": float(p.mean()), "votes": {}}
    for buy, sell in ((0.60, 0.40), (0.55, 0.45)):
        buys, sells = int((p > buy).sum()), int((p < sell).sum())
        print(f"  votes @ {buy:.2f}/{sell:.2f}: BUY {buys:>5}  "
              f"SELL {sells:>5}  ABSTAIN {len(p)-buys-sells:>5}")
        report["votes"][f"{buy:.2f}/{sell:.2f}"] = {
            "buy": buys, "sell": sells, "abstain": len(p) - buys - sells}
    print("=== DIAGNOSTICS DONE ===")
    return report


def train(symbol: str = C.SYMBOL, quick: bool = True,
          walk_forward: bool = True, export_path: Path | None = None,
          max_per_tf: int | None = None, balanced: bool = False) -> dict:
    started = time.time()
    print(f"Building dataset ({'Colab quick' if quick else 'full'} mode"
          f"{' - balanced sampling' if balanced else ''})...")
    X, y, times, tfs = build_dataset(symbol, max_per_tf, balanced=balanced)
    print(f"Total samples: {len(y)}  features: {X.shape[1]}")

    train_idx, valid_idx = L.time_split(times)
    if len(valid_idx) < 100 or len(train_idx) < 100:
        # tiny synthetic/smoke datasets: fall back to a random split for tests
        rng = np.random.default_rng(C.SEED)
        perm = rng.permutation(len(y))
        train_idx, valid_idx = perm[:int(len(perm) * .75)], perm[int(len(perm) * .75):]
        print("  (time split too small -> random split for smoke test)")

    baseline = make_pipeline(StandardScaler(), LogisticRegression(max_iter=300,
                                                                   random_state=C.SEED))
    baseline.fit(X[train_idx], y[train_idx])
    _metrics("logistic(base)", baseline, X[valid_idx], y[valid_idx])

    model = _model(quick)
    model.fit(X[train_idx], y[train_idx])
    _metrics("GBM(holdout)", model, X[valid_idx], y[valid_idx])

    # Final model sees all data (train + holdout) before export.
    final = _model(quick)
    final.fit(X, y)
    diff = EX.verify(final, y, X[:min(2000, len(X))])

    folds = C.COLAB_FOLDS if quick else C.WALK_FORWARD_FOLDS
    if walk_forward:
        for fold, tr, va in L.purged_folds(times, folds=folds):
            if len(va) < 50 or len(tr) < 200:
                continue
            fold_model = _model(quick)
            fold_model.fit(X[tr], y[tr])
            p = fold_model.predict_proba(X[va])[:, 1]
            print(f"  walk-forward fold {fold}: n={len(va)} auc={roc_auc_score(y[va], p):.4f}"
                  f"  p_mean={p.mean():.3f}")
            if not quick:
                EX.export(fold_model, y[tr],
                          C.MODELS_DIR / f"fold_{fold}.mqh",
                          {"walk_forward_fold": fold})

    info = EX.export(final, y, export_path, {
        "symbol": symbol,
        "mode": "colab-quick" if quick else "full",
        "balanced_sampling": balanced,
        "samples": int(len(y)),
        "holdout_auc": float(roc_auc_score(y[valid_idx],
                                           model.predict_proba(X[valid_idx])[:, 1])),
        "train_seconds": round(time.time() - started, 1),
        "export_check_max_diff": diff,
        "timeframes": list(C.TIMEFRAMES),
    })

    C.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    import joblib
    joblib.dump(final, C.MODELS_DIR / "last_model.joblib")
    (C.MODELS_DIR / "last_train_report.json").write_text(
        json.dumps(info, indent=2), encoding="utf-8")

    print(f"\nExported: {info['path']}")
    print(f"Model hash: {info['hash']}   elapsed: {info['train_seconds']}s")
    return info


def run_colab(upload_folder: str = "/content/research", symbol: str = C.SYMBOL,
              walk_forward: bool = True, balanced: bool = False) -> dict:
    """Convenience entry point used by research/ColabTrain.ipynb."""
    C.DATA_DIR = Path(upload_folder) / "data"
    C.MODELS_DIR = Path(upload_folder) / "models"
    C.INCLUDE_DIR = Path(upload_folder) / "include"
    return train(symbol=symbol, quick=True, walk_forward=walk_forward,
                 balanced=balanced,
                 export_path=C.INCLUDE_DIR / "PatternModel.mqh")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--full", action="store_true", help="use full-size model/data caps")
    ap.add_argument("--no-walk", action="store_true", help="skip walk-forward folds")
    ap.add_argument("--symbol", default=C.SYMBOL)
    ap.add_argument("--max-per-tf", type=int, default=None)
    ap.add_argument("--export", type=Path, default=None)
    ap.add_argument("--balanced", action="store_true",
                    help="stratified up/down sampling per timeframe")
    ap.add_argument("--diagnose", action="store_true",
                    help="report label/calibration/vote imbalance; export nothing")
    args = ap.parse_args()
    if args.diagnose:
        diagnose(symbol=args.symbol, max_per_tf=args.max_per_tf)
    else:
        train(symbol=args.symbol, quick=not args.full,
              walk_forward=not args.no_walk, export_path=args.export,
              max_per_tf=args.max_per_tf, balanced=args.balanced)
