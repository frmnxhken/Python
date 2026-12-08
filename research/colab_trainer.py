"""Google Colab free-tier entry point.

Run this INSIDE Colab after uploading research_colab.zip:

    !unzip -o research_colab.zip -d /content/
    %run /content/research/colab_trainer.py

It trains with capped samples / small trees, writes PatternModel.mqh and
offers it as a download. No MetaTrader5 package is needed in Colab.
"""

import argparse
import sys
import time
from pathlib import Path

ROOT = Path("/content")
RESEARCH = ROOT / "research"
if not (RESEARCH / "train.py").exists():
    # Local testing outside Colab: fall back to this file's own directory.
    RESEARCH = Path(__file__).resolve().parent
sys.path.insert(0, str(RESEARCH))

import config as C            # noqa: E402
import train as T             # noqa: E402


def main(use_demo_data: bool = False, walk_forward: bool = True,
         diagnose_only: bool = False, balanced: bool = False):
    if not (RESEARCH / "train.py").exists():
        raise FileNotFoundError("Upload research_colab.zip first (see notebook).")

    if diagnose_only:
        # Read-only: inspect label balance / calibration before committing to a
        # training run. No model is exported or downloaded in this mode.
        T.diagnose(symbol=C.SYMBOL)
        print("\n=== DIAGNOSTICS DONE ===")
        print("Review the vote split above, then run with --balanced for the challenger.")
        return {}

    if use_demo_data or not list((RESEARCH / "data").glob("*.csv")):
        print("No cached CSVs found - generating deterministic synthetic bars for a smoke test.")
        import data as D
        D.synthetic()

    started = time.time()
    info = T.run_colab(upload_folder=str(RESEARCH), walk_forward=walk_forward,
                       balanced=balanced)
    model_path = Path(info["path"])

    print("\n=== DONE ===")
    print(f"model hash : {info['hash']}")
    print(f"trees      : {info['n_trees']}")
    print(f"samples    : {info['samples']}")
    print(f"balanced   : {info.get('balanced_sampling', False)}")
    print(f"holdout AUC: {info['holdout_auc']:.4f}")
    print(f"seconds    : {info['train_seconds']}")

    try:
        from google.colab import files
        files.download(str(model_path))
        print("Downloading PatternModel.mqh -> copy it into MQL5/Include/")
    except ImportError:
        print(f"Local run: copy {model_path} into {C.INCLUDE_DIR}/")
    print(f"total wall time {time.time() - started:.1f}s")
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--diagnose-only", action="store_true",
                    help="report label/calibration/vote imbalance; export nothing")
    ap.add_argument("--balanced", action="store_true",
                    help="train the challenger with stratified up/down sampling")
    ap.add_argument("--no-walk", action="store_true", help="skip walk-forward folds")
    ap.add_argument("--synthetic", action="store_true",
                    help="use synthetic bars when no cached CSVs are present")
    args = ap.parse_args()
    main(use_demo_data=args.synthetic, walk_forward=not args.no_walk,
         diagnose_only=args.diagnose_only, balanced=args.balanced)
