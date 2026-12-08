"""Verify that MQL5 and Python compute identical features and votes.

1. In MT5, run Scripts/DumpFeatures.mq5 (it writes MQL5/Files/features_dump.csv).
2. Here, run: .\\venv\\Scripts\\python.exe -m research.parity
No backtest result is trustworthy until this passes.
"""

import io
from pathlib import Path

import numpy as np

try:                                    # package import or Colab flat import
    from . import config as C
    from . import data as D
    from . import features as F
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]
    import data as D                    # type: ignore[no-redef]
    import features as F                # type: ignore[no-redef]


def _load_dump(path: Path):
    if not path.exists():
        raise FileNotFoundError(
            f"Missing {path}. Run the MQL5 script Scripts/DumpFeatures.mq5 first.")
    raw = path.read_bytes()
    # MQL5 FileOpen() without FILE_ANSI writes UTF-16 (BOM FF FE / FE FF).
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig")
    return np.genfromtxt(io.StringIO(text), delimiter=",", names=True,
                         dtype=None, ndmin=1)


def check(path: Path | None = None, tolerance: float = 1e-6) -> bool:
    path = path or C.FILES_DIR / "features_dump.csv"
    rows = _load_dump(path)
    max_diffs = np.zeros(C.N_FEATURES)
    vote_errors = 0
    checked = 0
    skipped_warmup = 0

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
            # The cached CSV does not reach far enough back to rebuild the
            # MQL5 warmup window for this dump row. Refresh that TF with a
            # longer MT5 history window; do not crash the whole gate.
            skipped_warmup += 1
            continue
        got = F.compute_features(rates["open"], rates["high"],
                                 rates["low"], rates["close"], index=idx)
        want = np.array([float(r[f"f{i}"]) for i in range(C.N_FEATURES)])
        max_diffs = np.maximum(max_diffs, np.abs(got - want))
        p_up = float(r["p_up"])
        vote = 1 if p_up > C.BUY_THRESHOLD else (-1 if p_up < C.SELL_THRESHOLD else 0)
        if vote != int(r["vote"]):
            vote_errors += 1
        checked += 1

    if checked == 0:
        raise RuntimeError("No dump rows matched cached history - check symbol/TF/time.")

    print(f"parity check: {checked} rows from {path}")
    if skipped_warmup:
        print(f"  skipped {skipped_warmup} rows with insufficient cached warmup "
              f"(index < {C.WARMUP_BARS - 1}) - refresh that TF's history")
    for i, name in enumerate(C.FEATURE_NAMES):
        flag = "OK " if max_diffs[i] <= tolerance else "BAD"
        print(f"  {flag} f{i:<2} {name:<18} max|diff|={max_diffs[i]:.3e}")
    print(f"  votes mismatched: {vote_errors}")
    ok = bool(np.all(max_diffs <= tolerance) and vote_errors == 0)
    print("RESULT:", "PASS - MQL5 and Python agree" if ok else "FAIL - fix feature drift")
    return ok


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", type=Path, default=None)
    ap.add_argument("--tol", type=float, default=1e-6)
    args = ap.parse_args()
    if not check(args.csv, args.tol):
        raise SystemExit(1)
