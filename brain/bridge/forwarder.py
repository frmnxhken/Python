"""Local forwarder for the Phase E JSON bridge (PLAN-2026-11-20-04).

Watches MQL5\\Files for snapshot_<sequence>.json and writes
decision_<sequence>.json atomically. Two modes:

  --local   call the Kaggle decision service in-process (no VPS; dev/demo)
  --vps-url http://<host>:<port>/decision, with --token shared secret

Fail-closed: on any error NO decision file is written, so the EA halts new
entries. Cache by sequence so a snapshot is never processed twice.

Run from the project root:
    .\\venv\\Scripts\\python.exe -m brain.bridge.forwarder --once --local
    .\\venv\\Scripts\\python.exe -m brain.bridge.forwarder --loop --vps-url http://127.0.0.1:8000/decision
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
import urllib.error
import urllib.request

from .decision_service import decide, decide_fusion, KaggleModel, SNAPSHOT_SCHEMA
from ..fusion import sanitize_decision

ROOT = Path(__file__).resolve().parent.parent.parent
FILES_DIR = ROOT.parents[2] / "MQL5" / "Files"


def _write_atomic(path: Path, obj: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _post(url: str, token: str, snapshot: dict, timeout: float) -> dict | None:
    req = urllib.request.Request(
        url,
        data=json.dumps(snapshot).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Auth-Token": token},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        print(f"VPS decision failed: {exc}")
        return None


def process_once(files_dir: Path, model: KaggleModel, *,
                 vps_url: str | None, token: str, timeout: float,
                 state: set[int], fusion: bool = False) -> int:
    done = 0
    for snap in sorted(files_dir.glob("snapshot_*.json")):
        try:
            seq = int(snap.stem.split("_")[1])
        except (IndexError, ValueError):
            continue
        if seq in state:
            continue
        try:
            data = json.loads(snap.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            print(f"bad snapshot {snap.name}: {exc}")
            continue
        if data.get("schema") != SNAPSHOT_SCHEMA:
            print(f"bad schema in {snap.name}")
            continue

        if vps_url:
            decision = _post(vps_url, token, data, timeout)
        elif fusion:
            decision = decide_fusion(data)
        else:
            decision = decide(data, model)

        if decision is None:
            print(f"NO decision for {snap.name} (fail closed)")
            continue
        try:
            decision = sanitize_decision(decision)
        except ValueError as exc:
            print(f"REJECTED unsafe decision for {snap.name}: {exc}")
            continue
        out = files_dir / f"decision_{seq}.json"
        _write_atomic(out, decision)
        state.add(seq)
        done += 1
        score = decision.get("combined_score", decision.get("fundamental_score", 0.0))
        print(f"{snap.name} -> {out.name}: {decision['direction']} ({score:+.2f})")
    return done


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Phase E snapshot/decision forwarder")
    ap.add_argument("--once", action="store_true", help="one scan then exit")
    ap.add_argument("--loop", action="store_true", help="keep polling")
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--files-dir", type=Path, default=FILES_DIR)
    ap.add_argument("--local", action="store_true",
                    help="explicitly use the in-process Kaggle decision service (default)")
    ap.add_argument("--vps-url", help="POST snapshots here (PLAN-04)")
    ap.add_argument("--token", default=os.environ.get("PHASE_E_TOKEN", "dev-token"))
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--live-adapter", action="store_true")
    ap.add_argument("--fusion", action="store_true",
                    help="local two-score fusion (EA tech score + AI news score)")
    args = ap.parse_args(argv)

    files_dir = Path(args.files_dir)
    files_dir.mkdir(parents=True, exist_ok=True)
    model = KaggleModel(live_adapter=args.live_adapter)
    state: set[int] = set()
    while True:
        n = process_once(files_dir, model, vps_url=args.vps_url,
                         token=args.token, timeout=args.timeout, state=state,
                         fusion=args.fusion)
        if args.loop:
            time.sleep(args.interval)
            continue
        print(f"processed {n} new snapshot(s)")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
