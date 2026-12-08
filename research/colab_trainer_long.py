"""Google Colab entry point for the dedicated LONG core model (Phase B).

    !unzip -o research_colab.zip -d /content/
    %run /content/research/colab_trainer_long.py

Writes /content/research/include/PatternModelLong.mqh for download.
The frozen baseline PatternModel.mqh is never written by this script.
"""

import sys
import time
from pathlib import Path

ROOT = Path("/content")
RESEARCH = ROOT / "research"
if not (RESEARCH / "train_long.py").exists():
    RESEARCH = Path(__file__).resolve().parent
sys.path.insert(0, str(RESEARCH))

import config as C            # noqa: E402
import train_long as TL       # noqa: E402


def main(walk_forward: bool = True):
    if not (RESEARCH / "train_long.py").exists():
        raise FileNotFoundError("Upload research_colab.zip first (see notebook).")
    started = time.time()
    info = TL.run_colab_long(upload_folder=str(RESEARCH),
                             walk_forward=walk_forward)
    model_path = Path(info["path"])

    print("\n=== DONE (LONG) ===")
    print(f"model hash : {info['hash']}")
    print(f"trees      : {info['n_trees']}")
    print(f"samples    : {info['samples']}")
    print(f"holdout AUC: {info['holdout_auc']:.4f}")
    print(f"BUY votes  : {info['buy_votes']['buy']}")
    print(f"seconds    : {info['train_seconds']}")
    if info["buy_votes"]["buy"] == 0:
        print("WARNING: no BUY votes - do not promote until this is fixed.")

    try:
        from google.colab import files
        files.download(str(model_path))
        print("Downloading PatternModelLong.mqh -> copy into MQL5/Include/")
    except ImportError:
        print(f"Local run: copy {model_path} into {C.INCLUDE_DIR}/")
    print(f"total wall time {time.time() - started:.1f}s")
    return info


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-walk", action="store_true")
    args = ap.parse_args()
    main(walk_forward=not args.no_walk)
