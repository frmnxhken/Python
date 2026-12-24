"""Order message formatting for the gateway (server side, no MT5 needed)."""
from __future__ import annotations

from datetime import datetime, timezone

MAGIC_LAYERS = {
    123456: "CORE", 123457: "SCALP", 123458: "HEDGE",
    223460: "HARMONIC", 223461: "HARMONIC", 223462: "VOLUME",
}
BOT_OPEN_LABELS = {
    "pattern": "Pattern bot open",
    "harmonic": "Harmonic bot open",
    "volume": "Volume bot open",
}
MAGIC_BOT = {
    123456: "pattern", 123457: "pattern", 123458: "pattern",
    223460: "harmonic", 223461: "harmonic", 223462: "volume",
}


def bot_open_label(order: dict) -> str:
    """Resolve '<Bot> bot open' from an explicit bot key or magic."""
    key = str(order.get("bot") or "").strip().lower()
    if key in BOT_OPEN_LABELS:
        return BOT_OPEN_LABELS[key]
    try:
        magic = int(order.get("magic") or 0)
    except (TypeError, ValueError):
        magic = 0
    return BOT_OPEN_LABELS.get(MAGIC_BOT.get(magic), f"Unknown bot open (magic {magic})")


def _f(value, digits: int = 2, fallback: str = "-") -> str:
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return fallback


def format_order(order: dict) -> str:
    """Render the same layout the PC watcher produces, from a plain dict."""
    symbol = str(order.get("symbol", "?"))
    side = str(order.get("side", "?")).upper()
    lot = _f(order.get("lot"), 2)
    open_px = order.get("open")
    sl = order.get("sl")
    tp = order.get("tp")
    ticket = order.get("ticket", "?")
    layer = order.get("layer") or MAGIC_LAYERS.get(int(order.get("magic") or 0), "")
    stamp = order.get("time") or datetime.now(timezone.utc).strftime("%Y.%m.%d %H:%M:%S")

    lines = [bot_open_label(order)]
    if order.get("account"):
        lines[0] += f" | {order['account']}"
    lines.append(f"{symbol}  {side}  {lot}")
    lines.append(f"open  {_f(open_px)}")
    lines.append(f"SL    {_f(sl)}")
    lines.append(f"TP    {_f(tp)}")
    head = f"ticket {ticket}" + (f" | {layer}" if layer else "")
    try:
        risk = abs(float(open_px) - float(sl))
        reward = abs(float(tp) - float(open_px))
        if risk > 0 and reward > 0:
            head += f" | R:R 1:{reward / risk:.2f}"
    except (TypeError, ValueError):
        pass
    lines.append(head)
    reason = str(order.get("reason") or "").strip()
    if reason:
        lines.append(f"reason: {reason}")
    lines.append(str(stamp))
    return "\n".join(lines)
