"""Parity gate for the M5 scalp model (Phase B).

1. In MT5 run Scripts/DumpFeaturesScalp.mq5 -> MQL5/Files/features_dump_scalp.csv
2. Locally run: .\\venv\\Scripts\\python.exe -m research.parity_scalp

Checks 12 features, P(up) and the resulting BUY/SELL vote on M5 bars.
Must PASS before any scalp backtest is trusted. Results remain PROVISIONAL
until real-tick history accumulates.
"""

from pathlib import Path

import numpy as np

try:                                    # package import or Colab flat import
    from . import config as C
    from . import data as D
    from . import features as F
    from . import parity as P
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]
    import data as D                    # type: ignore[no-redef]
    import features as F                # type: ignore[no-redef]
    import parity as P                  # type: ignore[no-redef]

DUMP = "features_dump_scalp.csv"


def check(path: Path | None = None, tolerance: float = 1e-6,
          check_probability: bool = True) -> bool:
    path = path or C.FILES_DIR / DUMP
    rows = P._load_dump(path)
    max_diffs = np.zeros(C.N_FEATURES)
    max_p_diff = 0.0
    vote_errors = 0
    checked = 0
    skipped_warmup = 0

    model = None
    model_path = C.MODELS_DIR / "last_model_scalp.joblib"
    if check_probability and model_path.exists():
        import joblib
        model = joblib.load(model_path)
    elif check_probability:
        print(f"  note: {model_path.name} not found - skipping P(up) comparison")

    for r in rows:
        tf = str(r["tf"])
        symbol = str(r["symbol"])
        target_time = int(r["time"])
        rates = D.load(symbol, tf)
        matches = np.where(rates["time"] == target_time)[0]
        if len(matches) == 0:
            print(f"  skip: no cached {symbol} {tf} bar at {target_time}")
            continue
        idx = int(matches[0])
        if idx < C.WARMUP_BARS - 1:
            skipped_warmup += 1
            continue
        got = F.compute_features(rates["open"], rates["high"],
                                 rates["low"], rates["close"], index=idx)
        want = np.array([float(r[f"f{i}"]) for i in range(C.N_FEATURES)])
        max_diffs = np.maximum(max_diffs, np.abs(got - want))

        p_up = float(r["p_up"])
        if model is not None:
            p_expect = float(model.predict_proba(got.reshape(1, -1))[0, 1])
            max_p_diff = max(max_p_diff, abs(p_up - p_expect))
        vote = 1 if p_up > C.SCALP_BUY_THRESHOLD else (
            -1 if p_up < C.SCALP_SELL_THRESHOLD else 0)
        if vote != int(r["vote"]):
            vote_errors += 1
        checked += 1

    if checked == 0:
        raise RuntimeError("No dump rows matched cached history - check symbol/TF/time.")

    print(f"scalp parity: {checked} rows from {path}")
    if skipped_warmup:
        print(f"  skipped {skipped_warmup} rows with insufficient cached warmup "
              f"(index < {C.WARMUP_BARS - 1}) - refresh that TF's history")
    for i, name in enumerate(C.FEATURE_NAMES):
        flag = "OK " if max_diffs[i] <= tolerance else "BAD"
        print(f"  {flag} f{i:<2} {name:<18} max|diff|={max_diffs[i]:.3e}")
    print(f"  max|P_mql - P_python| = {max_p_diff:.3e}")
    print(f"  votes mismatched: {vote_errors}")
    ok = bool(np.all(max_diffs <= tolerance) and max_p_diff <= 1e-5
              and vote_errors == 0)
    print("RESULT:", "PASS - scalp model parity OK (provisional)" if ok
          else "FAIL - fix feature/model drift")
    return ok


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", type=Path, default=None)
    ap.add_argument("--tol", type=float, default=1e-6)
    ap.add_argument("--no-prob", action="store_true")
    args = ap.parse_args()
    if not check(args.csv, args.tol, check_probability=not args.no_prob):
        raise SystemExit(1)
