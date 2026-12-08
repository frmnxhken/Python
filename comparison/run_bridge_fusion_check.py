"""Offline AIMode=0 log-only bridge round-trip check.

Builds a realistic phase_e_snapshot_v1 from the FROZEN model on the last closed
M30/H1/D1 bar before a labeled news event, runs the real decision service in
--fusion mode, validates the decision with the same rules as PhaseEBridge.mq5,
and prints the rows the EA would write to PhaseEBridge.csv.

OFFLINE CHECK ONLY: this does not attach the EA and does not create a real
PhaseEBridge.csv. The live log-only confirmation still requires PhaseEBridge
on a demo chart. Run with the light venv:

    .\\venv\\Scripts\\python.exe -m comparison.run_bridge_fusion_check
"""
from __future__ import annotations

import bisect
import csv
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brain.fusion import build_decision, load_news_scores  # noqa: E402
from research import config as C  # noqa: E402
from research.features import compute_features  # noqa: E402
from research.mqh_model import load_model, predict  # noqa: E402

OUT_DIR = ROOT / "Temp" / "opencode" / "bridge_check"
PRED_CSV = ROOT / "comparison" / "news_only_predictions.csv"
DECISION_SERVICE = ROOT / "brain" / "bridge" / "decision_service.py"
PY = ROOT / "venv" / "Scripts" / "python.exe"
REPORT = ROOT / "comparison" / "BRIDGE_FUSION_CHECK.md"

SEQUENCE = 1
MIN_CONF = 0.50
MAX_AGE_SEC = 120
SCHEMA = "phase_e_snapshot_v1"
DECISION_V2 = "phase_e_decision_v2"


def load_rates(tf: str) -> dict:
    rows = list(csv.DictReader((C.DATA_DIR / f"{C.SYMBOL}_{tf}.csv").open(
        newline="", encoding="utf-8")))
    return {
        "time": np.asarray([int(r["time"]) for r in rows], dtype=np.int64),
        "open": np.asarray([float(r["open"]) for r in rows]),
        "high": np.asarray([float(r["high"]) for r in rows]),
        "low": np.asarray([float(r["low"]) for r in rows]),
        "close": np.asarray([float(r["close"]) for r in rows]),
    }


def prob_before(rates: dict, model: dict, epoch: int) -> float:
    i = bisect.bisect_left(rates["time"], int(epoch)) - 1
    if i < C.WARMUP_BARS - 1:
        raise ValueError("not enough closed bars")
    x = compute_features(rates["open"], rates["high"], rates["low"],
                         rates["close"], index=i)
    return predict(model, x)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    model = load_model()  # hash-enforced 52cb3372828cca11
    rows = list(csv.DictReader(PRED_CSV.open(newline="", encoding="utf-8")))
    scored = [r for r in rows if r.get("status") == "scored" and r.get("ai_score")]
    if not scored:
        raise SystemExit("no scored news events")
    rates = {tf: load_rates(tf) for tf in ("M30", "H1", "D1")}
    news_scores = load_news_scores()

    # Choose the first event whose real v2 decision clears the EA's default
    # MinConfidence=0.50, so the round-trip reaches the AI_FUSION log row.
    event = None
    probs: dict[str, float] = {}
    for candidate in scored:
        epoch_c = int(candidate["epoch"])
        try:
            p = {tf: prob_before(rates[tf], model, epoch_c) for tf in rates}
        except ValueError:
            continue
        snap_c = {"schema": SCHEMA, "sequence": SEQUENCE, "bar_epoch": epoch_c,
                  "technical": p,
                  "news": [{"time": epoch_c, "currency": "USD",
                            "impact": int(candidate["impact"]),
                            "title": candidate["title"]}]}
        d_c = build_decision(snap_c, news_scores)
        if d_c and float(d_c.get("confidence", 0)) >= MIN_CONF:
            event, probs = candidate, p
            break
    if event is None:
        raise SystemExit("no event clears MinConfidence=0.50 - EA would reject all")
    epoch = int(event["epoch"])
    vals = [p for p in probs.values() if abs(p - 0.5) >= 1e-9]
    tech = round(max(-1.0, min(1.0, (sum(vals) / len(vals) - 0.5) * 2.0)), 6) if vals else 0.0

    snap = {
        "schema": SCHEMA,
        "symbol": C.SYMBOL,
        "bar_time": dt.datetime.fromtimestamp(epoch, dt.timezone.utc).strftime("%Y.%m.%d %H:%M"),
        "bar_epoch": epoch,
        "sequence": SEQUENCE,
        "candle": {"open": 0.0, "high": 0.0, "low": 0.0, "close": 0.0, "volume": 0},
        "technical": {
            "M30": round(probs["M30"], 6), "H1": round(probs["H1"], 6),
            "D1": round(probs["D1"], 6), "W1": 0.5,
            "tech_score": tech, "model_hash": model["hash"],
        },
        "news": [{
            "time": epoch, "currency": "USD",
            "impact": int(event["impact"]), "title": event["title"],
            "forecast": event.get("forecast", "NA"), "prev": event.get("prev", "NA"),
        }],
        "account": {"balance": 1000.0, "equity": 1000.0, "free_margin_pct": 100.0},
        "positions": [], "spread_points": 50, "min_stop_points": 0,
    }
    snapshot_path = OUT_DIR / f"snapshot_{SEQUENCE}.json"
    snapshot_path.write_text(json.dumps(snap, indent=2), encoding="utf-8")

    cmd = [str(PY), "-m", "brain.bridge.decision_service", "--fusion",
           "--snapshot", str(snapshot_path)]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    print("decision_service exit:", proc.returncode)
    print(proc.stdout.strip())
    if proc.stderr.strip():
        print("stderr:", proc.stderr.strip())
    if proc.returncode != 0:
        return proc.returncode

    decision_path = OUT_DIR / f"decision_{SEQUENCE}.json"
    d = json.loads(decision_path.read_text(encoding="utf-8"))

    # Same validation as PhaseEBridge.mq5 lines 399-433.
    reasons = []
    if d.get("schema") != DECISION_V2:
        reasons.append("schema")
    if int(d.get("in_response_to", -1)) != SEQUENCE:
        reasons.append("sequence")
    if int(d.get("bar_epoch", -1)) != epoch:
        reasons.append("bar")
    created = int(d.get("created_epoch", 0))
    if created > 0 and int(time.time()) - created > MAX_AGE_SEC:
        reasons.append("stale")
    conf = float(d.get("confidence", 0.0))
    if conf < MIN_CONF:
        reasons.append("confidence")
    hint = d.get("action_hint") or d.get("direction")
    if hint not in ("BUY", "SELL", "NONE"):
        reasons.append("hint")

    rows_out = []
    if reasons:
        rows_out.append("AI_DECISION_REJECT," + ",".join(reasons))
    else:
        rows_out.append(f"AI_DECISION_OK,{hint},{conf:.4f},"
                        f"{float(d['combined_score']):.4f},{d.get('model','')}")
        rows_out.append(f"AI_FUSION,{hint},{float(d['tech_score']):.4f},"
                        f"{float(d['news_score']):.4f},{float(d['combined_score']):.4f}")
        if hint == "NONE":
            rows_out.append("AI_NO_DIRECTION")
        else:
            rows_out.append(f"AI_LOG_ONLY,{hint},AIMode=0  (no AI_PENDING_SET expected)")
    print("\n--- rows PhaseEBridge would write to PhaseEBridge.csv ---")
    for line in rows_out:
        print(line)

    report = [
        "# Offline AIMode=0 log-only bridge round-trip",
        "",
        "> OFFLINE CHECK ONLY. PhaseEBridge EA was not attached and no real "
        "`PhaseEBridge.csv` was created. Live log-only confirmation still requires "
        "the EA on a demo chart. No order was sent; AI/news remains NOT PROMOTED.",
        "",
        f"- Snapshot: `{snapshot_path.relative_to(ROOT)}` (schema `{SCHEMA}`, "
        f"sequence {SEQUENCE}, bar_epoch {epoch}).",
        f"- Frozen model hash: `{model['hash']}` (hash-enforced).",
        f"- Frozen-model P(up): M30 `{probs['M30']:.6f}`, H1 `{probs['H1']:.6f}`, "
        f"D1 `{probs['D1']:.6f}` → `tech_score={tech}`.",
        f"- News event: `{event['title']}` (impact {event['impact']}), "
        f"cached AI score `{event['ai_score']}`.",
        "- Decision service ran with `--fusion`; output is `phase_e_decision_v2`.",
        "",
        "## Decision JSON",
        "",
        "```json",
        json.dumps(d, indent=2),
        "```",
        "",
        "## EA validation (PhaseEBridge.mq5 rules)",
        "",
        f"Reject reasons: `{reasons if reasons else 'none'}` (schema, sequence, bar, "
        "staleness, confidence, hint).",
        "",
        "## Rows the EA would write to `MQL5\\Files\\PhaseEBridge.csv` with `AIMode=0`",
        "",
        "```",
        *rows_out,
        "```",
        "",
        "Because `AIMode=0`, the EA returns after `AI_LOG_ONLY`; there is no "
        "`AI_PENDING_SET` and no entry. The live check must confirm the same "
        "sequence in the real CSV.",
    ]
    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"\nreport -> {REPORT}")
    return 0 if not reasons else 3


if __name__ == "__main__":
    raise SystemExit(main())
