"""
Build and send a WhatsApp report combining:
- PatternBot validated reference + local log summary
- Harmonic EA log fields (HarmonicBotResearch.csv / HarmonicBot.csv)
- Harmonic scan reach probability (harmonic_scan.csv)

Sends as SEPARATE WhatsApp messages (separate chats):
  1) Open-order / active-signal report
  2) Probability / pattern report

Sends via VPS gateway webhook (PC -> VPS -> WhatsApp). No direct WA from PC.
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

# Load local .env (gitignored) so WA_WEBHOOK_URL/WA_WEBHOOK_TOKEN don't need
# to be set manually in PowerShell. Real secrets stay out of git.
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

try:
    from brain.gateway.channels import CHANNELS, SendError, send_webhook
except ImportError:
    from brain.gateway.channels import CHANNELS, SendError, send_webhook  # type: ignore

# ROOT = .../MQL5/Scripts/Python  -> MQL5/Files is ../../Files
FILES = ROOT.parent.parent / "Files"
HARMONIC_CSV = FILES / "harmonic_scan.csv"
HARMONIC_EA_CSV = FILES / "HarmonicBotResearch.csv"
HARMONIC_EA_CSV_FALLBACK = FILES / "HarmonicBot.csv"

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
        return float(str(v).replace(",", "."))
    except Exception:
        return default


def _safe_int(v, default=0):
    try:
        return int(float(str(v).replace(",", ".")))
    except Exception:
        return default


def _read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        return list(csv.DictReader(f))


def load_harmonic_scan(path: Path) -> dict:
    rows = _read_csv_rows(path)
    if not path.exists():
        return {"ok": False, "reason": f"missing {path}"}
    if not rows:
        return {"ok": False, "reason": "empty csv"}

    n = len(rows)

    def rate(key, true_val="1"):
        vals = [r.get(key, "") for r in rows if str(r.get(key, "")).strip() != ""]
        if not vals:
            return None
        return 100.0 * sum(1 for v in vals if str(v).strip() == true_val) / len(vals)

    def avg(key):
        real = []
        for r in rows:
            v = r.get(key, "")
            if v is None or str(v).strip() == "":
                continue
            real.append(_safe_float(v))
        return (sum(real) / len(real)) if real else None

    def count_hit(col):
        c = 0
        t = 0
        for r in rows:
            v = str(r.get(col, "")).strip().upper()
            if not v:
                continue
            t += 1
            if v == "HIT":
                c += 1
        return (100.0 * c / t) if t else None

    by_pat: dict[str, int] = {}
    for r in rows:
        p = str(r.get("pattern", "?") or "?")
        by_pat[p] = by_pat.get(p, 0) + 1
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
        "has_reach_cols": any(str(r.get("hit_tp1", "")).strip() != "" for r in rows),
    }


def load_patternbot(files_dir: Path) -> dict:
    candidates = [files_dir / "PatternBot_DemoForward.csv", files_dir / "PatternBot.csv"]
    found = [p for p in candidates if p.exists()]
    if not found:
        return {"ok": False, "reason": f"no PatternBot CSV in {files_dir}"}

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
            elif ev in ("PENDING_FILLED", "ORDER_FILLED"):
                fills += 1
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


def load_harmonic_ea_log(path: Path, fallback: Path) -> dict:
    src = path if path.exists() else (fallback if fallback.exists() else None)
    if src is None:
        return {"ok": False, "reason": f"missing {path.name} / {fallback.name}"}
    rows = _read_csv_rows(src)
    if not rows:
        return {"ok": True, "file": str(src), "rows": [], "n": 0}

    # normalize / keep known fields
    out = []
    for r in rows:
        ev = str(r.get("event", "")).upper()
        out.append({
            "time": r.get("time", ""),
            "event": ev,
            "symbol": r.get("symbol", ""),
            "tf": r.get("tf", ""),
            "pattern": r.get("pattern", ""),
            "dir": r.get("dir", ""),
            "score": r.get("score", ""),
            "ab_xa": r.get("ab_xa", ""),
            "bc_ab": r.get("bc_ab", ""),
            "cd_bc": r.get("cd_bc", ""),
            "ad_xa": r.get("ad_xa", ""),
            "prz_width_atr": r.get("prz_width_atr", ""),
            "rr_tp2": r.get("rr_tp2", ""),
            "entry": r.get("entry", ""),
            "sl": r.get("sl", ""),
            "tp1": r.get("tp1", ""),
            "tp2": r.get("tp2", ""),
            "tp3": r.get("tp3", ""),
            "d_price": r.get("d_price", ""),
            "x_price": r.get("x_price", ""),
            "spread_pts": r.get("spread_pts", ""),
            "trend": r.get("trend", ""),
            "trend_ok": r.get("trend_ok", ""),
            "harmonic_ok": r.get("harmonic_ok", ""),
            "volume_ok": r.get("volume_ok", ""),
            "candle_ok": r.get("candle_ok", ""),
            "match_count": r.get("match_count", ""),
            "match_pct": r.get("match_pct", ""),
            "volume_ratio": r.get("volume_ratio", ""),
            "score_pct": r.get("score_pct", ""),
            "lot": r.get("lot", ""),
            "ticket": r.get("ticket", ""),
            "magic": r.get("magic", ""),
            "note": r.get("note", ""),
        })
    return {"ok": True, "file": str(src), "rows": out, "n": len(out)}


def fmt_pct(v):
    return "n/a" if v is None else f"{v:.1f}%"


def fmt_num(v, nd=2):
    return "n/a" if v is None else f"{v:.{nd}f}"


def _fmt_row_line(r: dict) -> str:
    side = r.get("dir") or "-"
    pat = r.get("pattern") or "-"
    score = r.get("score") or "-"
    rr = r.get("rr_tp2") or "-"
    entry = r.get("entry") or "-"
    sl = r.get("sl") or "-"
    tp2 = r.get("tp2") or "-"
    ticket = str(r.get("ticket") or "0")
    lot = r.get("lot") or "-"
    note = r.get("note") or ""
    t = r.get("time") or ""
    parts = [f"{t} {pat} {side}", f"score={score}", f"RR={rr}", f"entry={entry}", f"sl={sl}", f"tp2={tp2}", f"lot={lot}"]
    if ticket not in ("", "0"):
        parts.append(f"ticket={ticket}")
    if note:
        parts.append(note)
    return " | ".join(parts)


def build_open_order_report(ea: dict) -> str:
    lines = []
    lines.append("HarmonicBotResearch - OPEN ORDER / SIGNAL REPORT")
    lines.append("(research only, not promoted)")
    lines.append("")
    if not ea.get("ok"):
        lines.append(f"EA log: {ea.get('reason','n/a')}")
        lines.append("")
        lines.append("No open-order/signal rows to report.")
        return "\n".join(lines)

    rows = ea.get("rows", [])
    lines.append(f"EA log: {Path(ea['file']).name} | rows={ea.get('n',0)}")
    # summarize by event
    counts: dict[str, int] = {}
    for r in rows:
        ev = r.get("event", "?")
        counts[ev] = counts.get(ev, 0) + 1
    if counts:
        summary = ", ".join(f"{k}:{v}" for k, v in sorted(counts.items()))
        lines.append(f"Events: {summary}")

    open_orders = [r for r in rows if r.get("event") == "ORDER_PLACED"]
    candidates = [r for r in rows if r.get("event") == "CANDIDATE"]
    skips = [r for r in rows if r.get("event") in ("SKIP", "ORDER_FAIL")]

    lines.append("")
    lines.append(f"[Open/Placed orders] ({len(open_orders)})")
    if open_orders:
        for r in open_orders[-10:]:
            lines.append("- " + _fmt_row_line(r))
    else:
        lines.append("- none")

    lines.append("")
    lines.append(f"[Latest candidates/signals] ({len(candidates)})")
    if candidates:
        for r in candidates[-5:]:
            lines.append("- " + _fmt_row_line(r))
    else:
        lines.append("- none")

    if skips:
        lines.append("")
        lines.append(f"[Skips/fails] ({len(skips)})")
        for r in skips[-5:]:
            lines.append("- " + _fmt_row_line(r))

    lines.append("")
    lines.append("Route: PC -> VPS gateway -> WhatsApp (no direct WA from PC).")
    return "\n".join(lines)


def build_probability_report(h: dict, p: dict, ea: dict) -> str:
    lines = []
    lines.append("HarmonicBotResearch - PROBABILITY / PATTERN REPORT")
    lines.append("(research only, NOT promoted)")
    lines.append("")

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

    lines.append("[Harmonic scan - reach probability]")
    if not h.get("ok"):
        lines.append(f"Harmonic: {h.get('reason','n/a')}")
    else:
        lines.append(f"File: {Path(h['file']).name} | {h['symbol']} {h['tf']} | n={h['n']}")
        lines.append(f"Hit: {fmt_pct(h['hit_pct'])} | Hit net (spread+slip): {fmt_pct(h['hit_net_pct'])}")
        if h.get("has_reach_cols"):
            lines.append(f"Reach prob (draw toward A): TP1(0.382AD) {fmt_pct(h['tp1_pct'])} | TP2(0.618AD) {fmt_pct(h['tp2_pct'])} | TP3(A) {fmt_pct(h['tp3_pct'])}")
            lines.append(f"Avg draw: MFE {fmt_num(h['avg_mfe_pct_ad'],1)}% of AD ({fmt_num(h['avg_mfe_atr'],2)} ATR) | MAE {fmt_num(h['avg_mae_pct_ad'],1)}% of AD ({fmt_num(h['avg_mae_atr'],2)} ATR)")
        else:
            lines.append("Reach prob (TP1/TP2/TP3 %AD): n/a (re-run HarmonicScan to populate new columns)")
            lines.append(f"Avg MFE {fmt_num(h['avg_mfe_atr'],2)} ATR | Avg MAE {fmt_num(h['avg_mae_atr'],2)} ATR")
        pats = ", ".join(f"{k}:{v}" for k, v in list(h["by_pattern"].items())[:8])
        lines.append(f"Patterns: {pats}")
        lines.append("Note: LOW_SAMPLE / scan-only / not validated / no edge claim.")

    lines.append("")
    lines.append("[Harmonic EA log (combined fields)]")
    if not ea.get("ok"):
        lines.append(f"EA log: {ea.get('reason','n/a')}")
    else:
        rows = ea.get("rows", [])
        cands = [r for r in rows if r.get("event") == "CANDIDATE"]
        placed = [r for r in rows if r.get("event") == "ORDER_PLACED"]
        lines.append(f"File: {Path(ea['file']).name} | rows={ea.get('n',0)} | candidates={len(cands)} | orders_placed={len(placed)}")
        if cands:
            by_pat: dict[str, int] = {}
            for r in cands:
                k = str(r.get("pattern") or "?")
                by_pat[k] = by_pat.get(k, 0) + 1
            by_pat = dict(sorted(by_pat.items(), key=lambda kv: (-kv[1], kv[0])))
            lines.append("Candidate patterns: " + ", ".join(f"{k}:{v}" for k, v in list(by_pat.items())[:8]))
            last = cands[-1]
            lines.append(f"Last candidate: {last.get('time')} {last.get('pattern')} {last.get('dir')} score={last.get('score')} rr={last.get('rr_tp2')} entry={last.get('entry')} sl={last.get('sl')} tp2={last.get('tp2')}")
        else:
            lines.append("No CANDIDATE rows yet (EA may be waiting for next closed bar).")

    lines.append("")
    lines.append("Route: PC -> VPS gateway -> WhatsApp (no direct WA from PC).")
    return "\n".join(lines)



def _pct_bool(rows: list[dict], key: str) -> float | None:
    vals = [str(r.get(key, "")).strip() for r in rows if str(r.get(key, "")).strip() != ""]
    if not vals:
        return None
    return 100.0 * sum(1 for v in vals if v in ("1", "true", "TRUE", "yes")) / len(vals)


def build_indicator_match_report(ea: dict) -> str:
    lines = []
    lines.append("HarmonicBotResearch - INDICATOR MATCH % REPORT")
    lines.append("(research only, not promoted)")
    lines.append("")
    lines.append("Trend basis: structure (HH/HL=UP, LH/LL=DOWN, else RANGE)")
    lines.append("Indicators: trend + harmonic score + volume spike + candle confirmation")
    lines.append("")
    if not ea.get("ok"):
        lines.append(f"EA log: {ea.get('reason','n/a')}")
        return "\n".join(lines)

    rows = ea.get("rows", [])
    cands = [r for r in rows if r.get("event") == "CANDIDATE"]
    lines.append(f"EA log: {Path(ea['file']).name} | candidates={len(cands)}")

    if not cands:
        lines.append("No CANDIDATE rows yet (wait for next closed bar).")
        return "\n".join(lines)

    # overall match rates
    trend_pct = _pct_bool(cands, "trend_ok")
    harm_pct = _pct_bool(cands, "harmonic_ok")
    vol_pct = _pct_bool(cands, "volume_ok")
    candle_pct = _pct_bool(cands, "candle_ok")
    # avg total match %
    match_vals = [_safe_float(r.get("match_pct", "")) for r in cands if str(r.get("match_pct", "")).strip() != ""]
    avg_match = (sum(match_vals) / len(match_vals)) if match_vals else None
    avg_score = None
    score_vals = [_safe_float(r.get("score_pct", "")) for r in cands if str(r.get("score_pct", "")).strip() != ""]
    if score_vals:
        avg_score = sum(score_vals) / len(score_vals)

    lines.append("")
    lines.append("[Per-indicator match rate across candidates]")
    lines.append(f"Trend aligned: {fmt_pct(trend_pct)}")
    lines.append(f"Harmonic score pass: {fmt_pct(harm_pct)}" + (f" (avg score {fmt_num(avg_score,1)}%)" if avg_score is not None else ""))
    lines.append(f"Volume spike: {fmt_pct(vol_pct)} (tick-volume SMA spike)")
    lines.append(f"Candle confirmation: {fmt_pct(candle_pct)}")
    lines.append(f"Average total match: {fmt_num(avg_match,1)}%" if avg_match is not None else "Average total match: n/a")

    # last candidates detail
    lines.append("")
    lines.append("[Latest candidates (indicator breakdown)]")
    for r in cands[-5:]:
        t = r.get("time", "")
        pat = r.get("pattern", "-")
        side = r.get("dir", "-")
        trend = r.get("trend", "-")
        mp = r.get("match_pct", "-")
        mc = r.get("match_count", "-")
        lines.append(f"- {t} {pat} {side} | trend={trend} | match={mp}% ({mc}/4)")
        lines.append(f"  trend_ok={r.get('trend_ok','-')} harmonic_ok={r.get('harmonic_ok','-')} volume_ok={r.get('volume_ok','-')} candle_ok={r.get('candle_ok','-')} score={r.get('score_pct','-')}% vol_ratio={r.get('volume_ratio','-')}")

    lines.append("")
    lines.append("Note: tick volume is a proxy on XAUUSD (MT5). Research only, not validated.")
    lines.append("Route: PC -> VPS gateway -> WhatsApp (no direct WA from PC).")
    return "\n".join(lines)

def send_report(text: str, args) -> None:
    if args.channel == "webhook" and (args.webhook_url or args.webhook_token):
        send_webhook(text, url=args.webhook_url, token=args.webhook_token)
        return
    CHANNELS[args.channel](text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Send HarmonicBotResearch open-order + probability reports to WhatsApp via VPS gateway")
    ap.add_argument("--harmonic", default=str(HARMONIC_CSV), help="harmonic_scan.csv path")
    ap.add_argument("--ea-log", default=str(HARMONIC_EA_CSV), help="HarmonicBotResearch CSV log")
    ap.add_argument("--files-dir", default=str(FILES), help="MQL5 Files dir")
    ap.add_argument("--channel", default=os.environ.get("REPORT_CHANNEL", "webhook"),
                    choices=sorted(CHANNELS))
    ap.add_argument("--webhook-url", default=os.environ.get("WA_WEBHOOK_URL"))
    ap.add_argument("--webhook-token", default=os.environ.get("WA_WEBHOOK_TOKEN"))
    ap.add_argument("--dry-run", action="store_true", help="print reports only, do not send")
    ap.add_argument("--only", choices=["open", "probability", "indicator", "both", "all"], default="all",
                    help="which report to send (all/both = all 3 messages)")
    args = ap.parse_args(argv)

    h = load_harmonic_scan(Path(args.harmonic))
    p = load_patternbot(Path(args.files_dir))
    ea = load_harmonic_ea_log(Path(args.ea_log), HARMONIC_EA_CSV_FALLBACK)

    want = args.only
    reports = []
    if want in ("open", "both", "all"):
        reports.append(("open-order", build_open_order_report(ea)))
    if want in ("probability", "both", "all"):
        reports.append(("probability", build_probability_report(h, p, ea)))
    if want in ("indicator", "both", "all"):
        reports.append(("indicator-match", build_indicator_match_report(ea)))

    for name, text in reports:
        print(f"===== {name} =====")
        print(text)
        print()

    if args.dry_run:
        return 0

    sent = 0
    for name, text in reports:
        try:
            send_report(text, args)
            print(f"[sent {name} via {args.channel}]")
            sent += 1
        except SendError as e:
            print(f"[send failed {name}] {e}", file=sys.stderr)
    return 0 if sent == len(reports) else 2


if __name__ == "__main__":
    raise SystemExit(main())
