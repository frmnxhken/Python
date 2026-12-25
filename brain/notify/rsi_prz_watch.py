"""
RSI PRZ (Potential Reversal Zone) analysis -> WhatsApp gateway.

Analysis only. No orders. No EA/model changes.

What it does
- Scans closed bars on M15/M30/H1/H4 (below D1).
- RSI(14, Wilder) touches: <=30 (oversold) and >=70 (overbought).
- For each touch bar records price range = high-low.
- Reports average touch-bar range and a PRZ price range per TF.
- Sends a WA message via the VPS gateway when price touches the PRZ high
  (standby alert), deduped per TF/side/bar.

Run:
    .\\venv\\Scripts\\python.exe -m brain.notify.rsi_prz_watch --dry-run
  .\\venv\\Scripts\\python.exe -m brain.notify.rsi_prz_watch --once --channel webhook
  .\\venv\\Scripts\\python.exe -m brain.notify.rsi_prz_watch --loop --interval 60 --channel webhook
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import MetaTrader5 as mt5
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

try:
    from brain.gateway.channels import CHANNELS, SendError, send_webhook
except ImportError:
    from brain.gateway.channels import CHANNELS, SendError, send_webhook  # type: ignore

TF_MAP = {
    "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30,
    "H1": mt5.TIMEFRAME_H1,
    "H4": mt5.TIMEFRAME_H4,
}
DEFAULT_TFS = ("M15", "M30", "H1", "H4")
STATE_PATH = Path(__file__).resolve().parent / "rsi_prz_state.json"


def rsi_wilder(closes: np.ndarray, period: int = 14) -> np.ndarray:
    closes = np.asarray(closes, dtype=float)
    out = np.full(len(closes), np.nan)
    if len(closes) <= period:
        return out
    deltas = np.diff(closes)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)
    avg_gain = gains[:period].mean()
    avg_loss = losses[:period].mean()
    rs = (avg_gain / avg_loss) if avg_loss != 0 else np.inf
    out[period] = 100.0 - 100.0 / (1.0 + rs)
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        if avg_loss == 0:
            out[i + 1] = 100.0 if avg_gain > 0 else 50.0
        else:
            rs = avg_gain / avg_loss
            out[i + 1] = 100.0 - 100.0 / (1.0 + rs)
    return out


@dataclass
class TouchStats:
    tf: str
    side: str          # 'oversold<=30' or 'overbought>=70'
    count: int
    avg_range: float
    avg_high: float
    avg_low: float
    last_touch_time: str
    last_touch_high: float
    last_touch_low: float
    last_touch_close: float
    last_touch_rsi: float


def _fmt_time(epoch: int) -> str:
    return time.strftime("%Y.%m.%d %H:%M", time.gmtime(epoch))


def compute_tf(symbol: str, tf_name: str, tf: int, lookback: int, period: int,
               oversold: float, overbought: float) -> dict:
    rates = mt5.copy_rates_from_pos(symbol, tf, 0, lookback + period + 5)
    if rates is None or len(rates) < period + 5:
        return {"tf": tf_name, "error": f"no rates ({mt5.last_error()})"}
    # use closed bars only (drop forming bar)
    rates = rates[:-1]
    closes = np.array([r["close"] for r in rates], dtype=float)
    highs = np.array([r["high"] for r in rates], dtype=float)
    lows = np.array([r["low"] for r in rates], dtype=float)
    times = [int(r["time"]) for r in rates]
    tick_vol = np.array([r["tick_volume"] for r in rates], dtype=float)
    rsi = rsi_wilder(closes, period)

    def collect(mask, side):
        idxs = np.where(mask)[0]
        if len(idxs) == 0:
            return None
        ranges = highs[idxs] - lows[idxs]
        last = int(idxs[-1])
        return TouchStats(
            tf=tf_name, side=side, count=int(len(idxs)),
            avg_range=float(ranges.mean()), avg_high=float(highs[idxs].mean()),
            avg_low=float(lows[idxs].mean()), last_touch_time=_fmt_time(times[last]),
            last_touch_high=float(highs[last]), last_touch_low=float(lows[last]),
            last_touch_close=float(closes[last]), last_touch_rsi=float(rsi[last]),
        )

    oversold_s = collect(rsi <= oversold, f"oversold<={oversold:g}")
    overbought_s = collect(rsi >= overbought, f"overbought>={overbought:g}")

    # volume/trend context for suggestion (analysis only)
    vol_n = 20
    avg_vol = float(tick_vol[-vol_n:].mean()) if len(tick_vol) >= vol_n else float(tick_vol.mean())
    last_vol = float(tick_vol[-1])
    rvol = (last_vol / avg_vol) if avg_vol > 0 else 1.0
    sma_n = 20
    sma20 = float(closes[-sma_n:].mean()) if len(closes) >= sma_n else float(closes.mean())
    prev_high = float(highs[-21:-1].max()) if len(highs) > 21 else float(highs[:-1].max())
    prev_low = float(lows[-21:-1].min()) if len(lows) > 21 else float(lows[:-1].min())
    last_close = float(closes[-1])
    trend = "bullish" if last_close >= sma20 else "bearish"

    return {
        "tf": tf_name,
        "bars": len(rates),
        "last_close": last_close,
        "last_rsi": float(rsi[-1]) if not np.isnan(rsi[-1]) else None,
        "oversold": oversold_s,
        "overbought": overbought_s,
        "rvol": rvol,
        "last_vol": last_vol,
        "avg_vol": avg_vol,
        "sma20": sma20,
        "trend": trend,
        "prev_high_20": prev_high,
        "prev_low_20": prev_low,
    }


def _fmt_stats(s: TouchStats | None) -> list[str]:
    if s is None:
        return ["  (no touches)"]
    return [
        f"  touches={s.count} avgRange={s.avg_range:.2f}",
        f"  PRZ price range: {s.avg_low:.2f} .. {s.avg_high:.2f}",
        f"  last touch: {s.last_touch_time} RSI={s.last_touch_rsi:.1f}",
        f"  last touch bar: L={s.last_touch_low:.2f} H={s.last_touch_high:.2f} C={s.last_touch_close:.2f}",
    ]


def build_message(symbol: str, results: list[dict], alerts: list[str], price: float = 0.0) -> str:
    lines = [
        "RSI PRZ ANALYSIS",
        f"Symbol: {symbol}",
        "TF: M15/M30/H1/H4 RSI(14) 30/70",
        "Learn window: previous candles (4-8 months default)",
        "Analysis only (no order)",
        "",
    ]
    # market suggestion (continue vs breakout supported by volume)
    lines.extend(market_suggestion(results, price))
    lines.append("")

    if alerts:
        lines.append("STANDBY (harga sentuh PRZ):")
        for a in alerts[:8]:
            lines.append(f"- {a}")
        lines.append("")

    for r in results:
        rvol = r.get("rvol")
        vol_s = f" RVOL={rvol:.2f}x" if isinstance(rvol, (int, float)) else ""
        lines.append(f"[{r['tf']}] close={r.get('last_close',0):.2f} RSI={_fmt(r.get('last_rsi'))}{vol_s}")
        if r.get("error"):
            lines.append(f"  err: {r['error']}")
            continue
        os_s = r.get("oversold")
        ob_s = r.get("overbought")
        if os_s:
            lines.append(f"  OS<=30: n={os_s.count} PRZ {os_s.avg_low:.2f}-{os_s.avg_high:.2f}")
        else:
            lines.append("  OS<=30: -")
        if ob_s:
            lines.append(f"  OB>=70: n={ob_s.count} PRZ {ob_s.avg_low:.2f}-{ob_s.avg_high:.2f}")
        else:
            lines.append("  OB>=70: -")
    lines.append("")
    lines.append("Route: PC->VPS->WA")
    return "\n".join(lines).strip()


def _fmt(v):
    return "n/a" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.1f}"


def find_alerts(results: list[dict], price: float) -> list[str]:
    alerts = []
    for r in results:
        for key in ("oversold", "overbought"):
            s = r.get(key)
            if not s:
                continue
            # "touch high notify wa to standby": current price touches PRZ high
            if price >= s.avg_high:
                alerts.append(f"{r['tf']} {s.side} PRZ high touched ({price:.2f} >= {s.avg_high:.2f}) standby")
            # also useful: touch PRZ low
            if price <= s.avg_low:
                alerts.append(f"{r['tf']} {s.side} PRZ low touched ({price:.2f} <= {s.avg_low:.2f}) standby")
    return alerts


def _pick_main(results: list[dict]) -> dict | None:
    by_tf = {r.get("tf"): r for r in results if not r.get("error")}
    for name in ("H1", "H4", "M30", "M15"):
        if name in by_tf:
            return by_tf[name]
    for r in results:
        if not r.get("error"):
            return r
    return None


def market_suggestion(results: list[dict], price: float) -> list[str]:
    # Analysis-only suggestion: continue vs breakout supported by volume.
    r = _pick_main(results)
    if r is None:
        return ["Saran: data tidak cukup (analisis saja)."]

    tf = r.get("tf", "?")
    close = float(r.get("last_close") or price)
    rvol = float(r.get("rvol") or 1.0)
    trend = str(r.get("trend") or "range")
    sma20 = float(r.get("sma20") or close)
    prev_high = float(r.get("prev_high_20") or close)
    prev_low = float(r.get("prev_low_20") or close)
    rsi = r.get("last_rsi")
    os_s = r.get("oversold")
    ob_s = r.get("overbought")

    high_vol = rvol >= 1.5
    low_vol = rvol <= 0.7
    breakout_up = close > prev_high and high_vol
    breakout_down = close < prev_low and high_vol
    # PRZ boundary breakout with volume support
    if ob_s and close > ob_s.avg_high and high_vol:
        breakout_up = True
    if os_s and close < os_s.avg_low and high_vol:
        breakout_down = True

    lines = [f"SARAN MARKET ({tf}, analisis saja):"]
    lines.append(f"Volume RVOL20: {rvol:.2f}x" + (" (tinggi)" if high_vol else " (rendah)" if low_vol else " (normal)"))
    lines.append(f"Trend: {trend} | RSI={_fmt(rsi)}")
    lines.append(f"Close: {close:.2f}")

    if breakout_up or breakout_down:
        arah = "BUY breakout" if breakout_up else "SELL breakout"
        lines.append(f"Arah: {arah}")
        lines.append("Didukung: volume tinggi")
        lines.append("Harga terindikasi akan breakout, tidak ada saran open order")
        return lines

    # Continue: suggest open price based on direction/PRZ
    if trend == "bullish":
        if os_s:
            open_price = min(close, os_s.avg_high)
            zone = f"{os_s.avg_low:.2f}-{os_s.avg_high:.2f}"
        else:
            open_price = min(close, sma20)
            zone = f"SMA20 {sma20:.2f}"
        lines.append("Arah: BUY lanjut")
        lines.append("Volume: tidak dukung breakout")
        lines.append(f"Saran open: BUY {open_price:.2f}")
        lines.append(f"Area PRZ/support: {zone}")
    else:
        if ob_s:
            open_price = max(close, ob_s.avg_low)
            zone = f"{ob_s.avg_low:.2f}-{ob_s.avg_high:.2f}"
        else:
            open_price = max(close, sma20)
            zone = f"SMA20 {sma20:.2f}"
        lines.append("Arah: SELL lanjut")
        lines.append("Volume: tidak dukung breakout")
        lines.append(f"Saran open: SELL {open_price:.2f}")
        lines.append(f"Area PRZ/resist: {zone}")

    lines.append("Catatan: analisis saja, bukan order.")
    return lines


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"sent": {}}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=1), encoding="utf-8")


def send_report(text: str, args) -> None:
    if args.channel == "webhook" and (args.webhook_url or args.webhook_token):
        send_webhook(text, url=args.webhook_url, token=args.webhook_token)
        return
    CHANNELS[args.channel](text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RSI PRZ analysis (30/70 touch-bar ranges) -> WA gateway")
    ap.add_argument("--symbol", default=os.environ.get("MT5_SYMBOL", "XAUUSD"))
    ap.add_argument("--lookback", type=int, default=0, help="closed bars to scan per TF (overrides --months when >0)")
    ap.add_argument("--months", type=int, default=6, help="learn from previous N months of candles (default 6, suggested 4-8)")
    ap.add_argument("--period", type=int, default=14)
    ap.add_argument("--oversold", type=float, default=30.0)
    ap.add_argument("--overbought", type=float, default=70.0)
    ap.add_argument("--tfs", default=",".join(DEFAULT_TFS), help="comma-separated TFs below D1")
    ap.add_argument("--channel", default=os.environ.get("REPORT_CHANNEL", os.environ.get("WA_CHANNEL", "stdout")),
                    choices=sorted(CHANNELS))
    ap.add_argument("--webhook-url", default=os.environ.get("WA_WEBHOOK_URL"))
    ap.add_argument("--webhook-token", default=os.environ.get("WA_WEBHOOK_TOKEN"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=60, help="seconds between checks in --loop")
    ap.add_argument("--alert-only", action="store_true", help="send WA only when standby alert triggers")
    args = ap.parse_args(argv)

    if not mt5.initialize():
        print("mt5.initialize failed:", mt5.last_error())
        return 2
    try:
        info = mt5.symbol_info_tick(args.symbol)
        if info is None:
            print("no tick for", args.symbol)
            return 2
        tfs = [t.strip().upper() for t in args.tfs.split(",") if t.strip()]
        state = load_state()
        sent = state.setdefault("sent", {})

        def bars_for_months(tf_name: str, months: int) -> int:
            # approximate bars per month (24/5 market); enough for 4-8 month learning window
            per_day = {"M15": 96, "M30": 48, "H1": 24, "H4": 6}.get(tf_name, 24)
            return max(200, months * 22 * per_day)

        def run_once():
            tick = mt5.symbol_info_tick(args.symbol)
            price = float(tick.bid) if tick else 0.0
            results = []
            for name in tfs:
                tf = TF_MAP.get(name)
                if tf is None:
                    results.append({"tf": name, "error": "unsupported TF"})
                    continue
                lookback = args.lookback if args.lookback > 0 else bars_for_months(name, args.months)
                results.append(compute_tf(args.symbol, name, tf, lookback, args.period,
                                          args.oversold, args.overbought))
            alerts = find_alerts(results, price)
            # dedupe alerts by key+day
            day = time.strftime("%Y%m%d", time.gmtime())
            new_alerts = []
            for a in alerts:
                k = f"{day}|{a}"
                if k not in sent:
                    new_alerts.append(a)
                    sent[k] = int(time.time())
            # keep state small
            if len(sent) > 2000:
                for k in sorted(sent)[:1000]:
                    sent.pop(k, None)
            msg = build_message(args.symbol, results, new_alerts, price=price)
            msg = msg.replace("Learn window: previous candles (4-8 months default)",
                              f"Learn window: last {args.months} months" + (" (bar override)" if args.lookback>0 else ""))
            print(msg)
            should_send = (not args.alert_only) or bool(new_alerts)
            if args.dry_run or not should_send:
                return 0
            try:
                send_report(msg, args)
                save_state(state)
                print(f"[sent via {args.channel}]")
            except SendError as e:
                print(f"[send failed] {e}", file=sys.stderr)
                return 1
            return 0

        if args.loop:
            while True:
                run_once()
                time.sleep(max(5, args.interval))
        else:
            return run_once()
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
