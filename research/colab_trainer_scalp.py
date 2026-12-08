"""Google Colab entry point for the M5 scalp model (Phase B).

    !unzip -o research_colab.zip -d /content/
    %run /content/research/colab_trainer_scalp.py

Writes /content/research/include/PatternModelScalp.mqh for download.
Requires XAUUSD_M5.csv in the zip (data.py --download --only M5).
"""

import sys
import time
from pathlib import Path

ROOT = Path("/content")
RESEARCH = ROOT / "research"
if not (RESEARCH / "train_scalp.py").exists():
    RESEARCH = Path(__file__).resolve().parent
sys.path.insert(0, str(RESEARCH))

import config as C            # noqa: E402
import train_scalp as TS      # noqa: E402


def main(walk_forward: bool = True):
    if not (RESEARCH / "train_scalp.py").exists():
        raise FileNotFoundError("Upload research_colab.zip first (see notebook).")
    if not list((RESEARCH / "data").glob("XAUUSD_M5.csv")):
        raise FileNotFoundError(
            "Missing XAUUSD_M5.csv. Locally run: "
            ".\\venv\\Scripts\\python.exe -m research.data --download --only M5 "
            "then re-pack with research.pack_data.")

    started = time.time()
    info = TS.run_colab_scalp(upload_folder=str(RESEARCH),
                              walk_forward=walk_forward)
    model_path = Path(info["path"])

    print("\n=== DONE (SCALP M5) ===")
    print(f"model hash : {info['hash']}")
    print(f"trees      : {info['n_trees']}")
    print(f"samples    : {info['samples']}")
    print(f"holdout AUC: {info['holdout_auc']:.4f}")
    print(f"BUY/SELL   : {info['votes']['buy']} / {info['votes']['sell']}")
    print(f"seconds    : {info['train_seconds']}")
    print("PROVISIONAL: validate on real ticks before any live use.")

    try:
        from google.colab import files
        files.download(str(model_path))
        print("Downloading PatternModelScalp.mqh -> copy into MQL5/Include/")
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
