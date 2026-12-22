"""
Build and send a WhatsApp report comparing PatternBot (validated baseline)
and Harmonic pattern scan "how far / reach probability" stats.

- PatternBot: reads local MQL5/Files/PatternBot*.csv for decision/trade outcomes;
  also includes the validated OOS baseline reference (frozen).
- Harmonic: reads MQL5/Files/harmonic_scan.csv (latest) and computes reach
  probabilities (TP1/TP2/TP3 hit %, avg MFE as % of AD, avg MFE/MAE ATR).

Sends via the VPS gateway webhook (PC -> VPS -> WhatsApp). No direct WA from PC.
No trading. No model changes.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from brain.gateway.channels import CHANNELS, SendError, send_webhook
except ImportError:
    from brain.gateway.channels import CHANNELS, SendError, send_webhook  # type: ignore

# ROOT = .../MQL5/Scripts/Python  -> MQL5/Files is ../../Files
FILES = ROOT.parent.parent / "Files"
HARMONIC_CSV = FILES / "harmonic_scan.csv"

# Frozen validated baseline (AGENTS.md) - reference only, not a live claim.
PATTERNBOT_BASELINE = {
    "label": "PatternBot SNIPE baseline (validated OOS, frozen 52cb3372828cca11)",
    "period": "2026-08-01..2026-11-18 (OOS, $1k, Every tick)",
    "result_usd": 1831.42,
    "decisions": 100,
    "decisions_note": "100 SELL / 0 BUY",
    "trades": 15,
    "tp": 6,
    "sl": 9,
    "gross_usd": 90.53,
}


def _safe_float(v, default=0.0):
    try:
        return float(v)
    except Exception:
        return default


def _safe_int(v, default=0):
    try:
        return int(float(v))
    except Exception:
        return default


def load_harmonic(path: Path) -> dict:
    if not path.exists():
        return {"ok": False, "reason": f"missing {path}"}
    rows = []
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(row)
    if not rows:
        return {"ok": False, "reason": "empty csv"}

    n = len(rows)
    def rate(key, true_val="1"):
        vals = [r.get(key, "") for r in rows if r.get(key, "") not in ("", None)]
        if not vals:
            return None
        return 100.0 * sum(1 for v in vals if str(v).strip() == true_val) / len(vals)

    def avg(key):
        vals = [_safe_float(r.get(key, "")) for r in rows if r.get(key, "") not in ("", None)]
        vals = [v for v in vals if r.get(key, "") != ""] if False else vals
        # keep zeros? they are meaningful; filter only missing
        real = []
        for r in rows:
            v = r.get(key, "")
            if v is None or str(v).strip() == "":
                continue
            real.append(_safe_float(v))
        return (sum(real) / len(real)) if real else None

    def count_hit(col):
        c = 0; t = 0
        for r in rows:
            v = str(r.get(col, "")).strip().upper()
            if not v:
                continue
            t += 1
            if v == "HIT":
                c += 1
        return (100.0 * c / t) if t else None

    # pattern breakdown
    by_pat = {}
    for r in rows:
        p = r.get("pattern", "?")
        by_pat.setdefault(p, 0)
        by_pat[p] += 1
    by_pat = dict(sorted(by_pat.items(), key=lambda kv: (-kv[1], kv[0])))

    return {
        "ok": True,
        "file": str(path),
        "n": n,
        "tf": rows[0].get("tf", "?"),
        "symbol": rows[0].get("symbol", "?"),
        "hit_pct": count_hit("hit"),
        "hit_net_pct": count_hit("hit_net"),
        "tp1_pct": rate("hit_tp1"),
        "tp2_pct": rate("hit_tp2"),
        "tp3_pct": rate("hit_tp3"),
        "avg_mfe_atr": avg("mfe_atr"),
        "avg_mae_atr": avg("mae_atr"),
        "avg_mfe_pct_ad": avg("mfe_pct_ad"),
        "avg_mae_pct_ad": avg("mae_pct_ad"),
        "by_pattern": by_pat,
        "has_reach_cols": any(r.get("hit_tp1", "") != "" for r in rows),
    }


def load_patternbot(files_dir: Path) -> dict:
    # Prefer explicit outcome-like CSVs; fall back to PatternBot.csv
    candidates = [
        files_dir / "PatternBot_DemoForward.csv",
        files_dir / "PatternBot.csv",
    ]
    found = [p for p in candidates if p.exists()]
    if not found:
        return {"ok": False, "reason": f"no PatternBot CSV in {files_dir}"}

    # aggregate simple counts from the main csv
    path = files_dir / "PatternBot.csv" if (files_dir / "PatternBot.csv").exists() else found[0]
    decisions = buys = sells = 0
    tp = sl = fills = 0
    rows_n = 0
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row:
                continue
            rows_n += 1
            ev = (row[0] or "").strip().upper()
            if ev == "DECISION":
                decisions += 1
                side = (row[2] if len(row) > 2 else "").upper()
                if side == "BUY":
                    buys += 1
                elif side == "SELL":
                    sells += 1
            elif ev == "PENDING_FILLED" or ev == "ORDER_FILLED":
                fills += 1
            # Heuristic: some logs encode SL/TP in later columns/text.
            line = ",".join(row).upper()
            if "TP_HIT" in line or ",TP," in line:
                tp += 1
            if "SL_HIT" in line or ",SL," in line:
                sl += 1
    return {
        "ok": True,
        "file": str(path),
        "rows": rows_n,
        "decisions": decisions,
        "buys": buys,
        "sells": sells,
        "fills": fills,
        "tp_hits": tp,
        "sl_hits": sl,
    }


def fmt_pct(v):
    return "n/a" if v is None else f"{v:.1f}%"


def fmt_num(v, nd=2):
    return "n/a" if v is None else f"{v:.{nd}f}"


def build_report(h: dict, p: dict) -> str:
    lines = []
    lines.append("Pattern report (research, NOT promoted)")
    lines.append("")
    # PatternBot
    b = PATTERNBOT_BASELINE
    lines.append("[PatternBot - validated OOS reference]")
    lines.append(b["label"])
    lines.append(f"Period: {b['period']}")
    lines.append(f"Result: {b['result_usd']:.2f} USD | decisions {b['decisions']} ({b['decisions_note']})")
    lines.append(f"Trades: {b['trades']} | TP {b['tp']} / SL {b['sl']} | gross {b['gross_usd']:.2f} USD")
    if b["trades"] > 0:
        lines.append(f"TP rate: {100.0*b['tp']/b['trades']:.1f}% | SL rate: {100.0*b['sl']/b['trades']:.1f}%")
    if p.get("ok"):
        lines.append(f"Local log: {Path(p['file']).name} rows={p['rows']} decisions={p['decisions']} (B{p['buys']}/S{p['sells']}) fills={p['fills']}")
    else:
        lines.append(f"Local log: {p.get('reason','n/a')}")
    lines.append("")
    # Harmonic
    lines.append("[Harmonic pattern scan - research]")
    if not h.get("ok"):
        lines.append(f"Harmonic: {h.get('reason','n/a')}")
    else:
        lines.append(f"File: {Path(h['file']).name} | {h['symbol']} {h['tf']} | n={h['n']}")
        lines.append(f"Hit: {fmt_pct(h['hit_pct'])} | Hit net (spread+slip): {fmt_pct(h['hit_net_pct'])}")
        if h.get("has_reach_cols"):
            lines.append(f"Reach prob (how far it drew toward A): TP1(0.382AD) {fmt_pct(h['tp1_pct'])} | TP2(0.618AD) {fmt_pct(h['tp2_pct'])} | TP3(A) {fmt_pct(h['tp3_pct'])}")
            lines.append(f"Avg draw: MFE {fmt_num(h['avg_mfe_pct_ad'],1)}% of AD ({fmt_num(h['avg_mfe_atr'],2)} ATR) | MAE {fmt_num(h['avg_mae_pct_ad'],1)}% of AD ({fmt_num(h['avg_mae_atr'],2)} ATR)")
        else:
            lines.append("Reach prob (TP1/TP2/TP3 %AD): n/a (re-run HarmonicScan to populate new columns)")
            lines.append(f"Avg MFE {fmt_num(h['avg_mfe_atr'],2)} ATR | Avg MAE {fmt_num(h['avg_mae_atr'],2)} ATR")
        pats = ", ".join(f"{k}:{v}" for k, v in list(h["by_pattern"].items())[:6])
        lines.append(f"Patterns: {pats}")
        lines.append("Note: LOW_SAMPLE / scan-only / not validated / no edge claim.")
    lines.append("")
    lines.append("Route: PC -> VPS gateway -> WhatsApp (no direct WA from PC).")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Send PatternBot vs Harmonic probability report to WhatsApp via VPS gateway")
    ap.add_argument("--harmonic", default=str(HARMONIC_CSV), help="harmonic_scan.csv path")
    ap.add_argument("--files-dir", default=str(FILES), help="MQL5 Files dir")
    ap.add_argument("--channel", default=os.environ.get("REPORT_CHANNEL", "webhook"),
                    choices=sorted(CHANNELS))
    ap.add_argument("--webhook-url", default=os.environ.get("WA_WEBHOOK_URL"))
    ap.add_argument("--webhook-token", default=os.environ.get("WA_WEBHOOK_TOKEN"))
    ap.add_argument("--dry-run", action="store_true", help="print report only, do not send")
    args = ap.parse_args(argv)

    h = load_harmonic(Path(args.harmonic))
    p = load_patternbot(Path(args.files_dir))
    report = build_report(h, p)
    print(report)

    if args.dry_run:
        return 0

    # Route through VPS gateway (webhook). This keeps WA creds off the PC.
    try:
        if args.channel == "webhook" and (args.webhook_url or args.webhook_token):
            send_webhook(report, url=args.webhook_url, token=args.webhook_token)
        else:
            # fallback to env-configured channel (still via gateway channels module)
            if args.channel == "webhook":
                send_webhook(report, url=args.webhook_url, token=args.webhook_token)
            else:
                CHANNELS[args.channel](report)
        print(f"\n[sent via {args.channel}]")
    except SendError as e:
        print(f"\n[send failed] {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
