"""Train the M5 scalp model (Phase B).

Uses the SAME 12-feature contract (research/features.py is generic over OHLC
arrays) but short-horizon, spread-aware labels on M5 bars. Exports a separate
header PatternModelScalp.mqh -> PatternPredictScalp() with unique symbols.

IMPORTANT: the broker's real-tick history starts 2026-11-18. Until weeks of
real ticks accumulate, any M5 result from generated ticks / 1-minute OHLC is
PROVISIONAL. Do not promote this model to live on such a result.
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
    from . import labels_scalp as LS
    from . import train as T
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]
    import data as D                    # type: ignore[no-redef]
    import export_mql5 as EX            # type: ignore[no-redef]
    import features as F                # type: ignore[no-redef]
    import labels as L                  # type: ignore[no-redef]
    import labels_scalp as LS           # type: ignore[no-redef]
    import train as T                   # type: ignore[no-redef]


def build_scalp_dataset(symbol: str = C.SYMBOL,
                        max_samples: int | None = None,
                        seed: int = C.SEED):
    """Build (X, y, times) from M5 bars with short-horizon barrier labels."""
    max_samples = max_samples or C.COLAB_MAX_SAMPLES_PER_TF
    try:
        rates = D.load(symbol, C.SCALP_TF)
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"{exc} Download M5 history first: "
            ".\\venv\\Scripts\\python.exe -m research.data --download --only M5 "
            "(check broker depth; real ticks may be shallow).") from exc

    x, times = F.features_for_rates(rates)
    decision_times = times + C.tf_seconds(C.SCALP_TF)   # bar close
    y = LS.make_scalp_labels(rates, decision_times)
    if len(y) != len(x):
        raise RuntimeError(f"label/feature length mismatch: {len(y)} vs {len(x)}")

    last = int(rates["time"][-1])
    horizon = C.SCALP_LABEL_HORIZON_BARS * C.tf_seconds(C.SCALP_TF)
    covered = decision_times <= last - horizon
    x, y, decision_times = x[covered], y[covered], decision_times[covered]
    if len(y) == 0:
        raise RuntimeError("No M5 samples with a complete label window. "
                           "The broker's M5 history is too shallow; collect "
                           "more data or reduce SCALP_LABEL_HORIZON_BARS.")

    rng = np.random.default_rng(seed)
    if len(x) > max_samples:
        keep = np.sort(rng.choice(len(x), size=max_samples, replace=False))
        x, y, decision_times = x[keep], y[keep], decision_times[keep]
    print(f"  M5  : {len(y):>5} usable  (up rate {y.mean():.3f})")
    return x, y, decision_times


def _vote_report(p: np.ndarray) -> dict:
    buy_cut, sell_cut = C.SCALP_BUY_THRESHOLD, C.SCALP_SELL_THRESHOLD
    buys = int((p > buy_cut).sum())
    sells = int((p < sell_cut).sum())
    print(f"  scalp votes @ {buy_cut:.2f}/{sell_cut:.2f}: BUY {buys:>5}  "
          f"SELL {sells:>5}  ABSTAIN {len(p)-buys-sells:>5}")
    return {"buy": buys, "sell": sells, "abstain": len(p) - buys - sells}


def train(symbol: str = C.SYMBOL, quick: bool = True,
          walk_forward: bool = True, export_path: Path | None = None,
          max_samples: int | None = None) -> dict:
    started = time.time()
    print("Building M5 SCALP dataset (spread-aware short-horizon labels)...")
    X, y, times = build_scalp_dataset(symbol, max_samples)
    print(f"Total samples: {len(y)}  features: {X.shape[1]}")

    train_idx, valid_idx = L.time_split(times,
                                        purge_hours=LS.scalp_purge_hours())
    if len(valid_idx) < 100 or len(train_idx) < 100:
        rng = np.random.default_rng(C.SEED)
        perm = rng.permutation(len(y))
        train_idx = perm[:int(len(perm) * .75)]
        valid_idx = perm[int(len(perm) * .75):]
        print("  (time split too small -> random split for smoke test)")

    model = T._model(quick)
    model.fit(X[train_idx], y[train_idx])
    T._metrics("scalp GBM(holdout)", model, X[valid_idx], y[valid_idx])
    p = model.predict_proba(X[valid_idx])[:, 1]
    vote_info = _vote_report(p)

    final = T._model(quick)
    final.fit(X, y)
    diff = EX.verify(final, y, X[:min(2000, len(X))])

    folds = C.COLAB_FOLDS if quick else C.WALK_FORWARD_FOLDS
    fold_auc = []
    if walk_forward:
        for fold, tr, va in L.purged_folds(
                times, folds=folds, purge_hours=LS.scalp_purge_hours()):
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
        "model_role": "scalp_m5",
        "mode": "colab-quick" if quick else "full",
        "samples": int(len(y)),
        "up_rate": float(y.mean()),
        "holdout_auc": float(roc_auc_score(y[valid_idx], p)),
        "walk_forward_auc": fold_auc,
        "votes": vote_info,
        "thresholds": {"buy": C.SCALP_BUY_THRESHOLD,
                       "sell": C.SCALP_SELL_THRESHOLD},
        "label_horizon_bars": C.SCALP_LABEL_HORIZON_BARS,
        "provisional": True,
        "train_seconds": round(time.time() - started, 1),
        "export_check_max_diff": diff,
        "timeframes": list(C.TIMEFRAMES_SCALP),
    }, spec=EX.SCALP)

    C.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    import joblib
    joblib.dump(final, C.MODELS_DIR / "last_model_scalp.joblib")
    (C.MODELS_DIR / "last_train_report_scalp.json").write_text(
        json.dumps(info, indent=2), encoding="utf-8")
    print(f"\nExported: {info['path']}")
    print(f"Scalp model hash: {info['hash']}   elapsed: {info['train_seconds']}s")
    print("PROVISIONAL until validated on weeks of real ticks.")
    return info


def run_colab_scalp(upload_folder: str = "/content/research",
                    symbol: str = C.SYMBOL, walk_forward: bool = True) -> dict:
    """Entry point used by research/ColabTrainScalp.ipynb."""
    C.DATA_DIR = Path(upload_folder) / "data"
    C.MODELS_DIR = Path(upload_folder) / "models"
    C.INCLUDE_DIR = Path(upload_folder) / "include"
    return train(symbol=symbol, quick=True, walk_forward=walk_forward,
                 export_path=C.INCLUDE_DIR / C.MODEL_SCALP_FILE)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--no-walk", action="store_true")
    ap.add_argument("--symbol", default=C.SYMBOL)
    ap.add_argument("--max-samples", type=int, default=None)
    ap.add_argument("--export", type=Path, default=None)
    args = ap.parse_args()
    train(symbol=args.symbol, quick=not args.full,
          walk_forward=not args.no_walk, export_path=args.export,
          max_samples=args.max_samples)
