"""WhatsApp notification watcher for Pattern/Harmonic/Volume bot open positions.

Why this is a Python sidecar and not EA code
--------------------------------------------
The EA has no notification code at all (no ``SendNotification`` / ``WebRequest``),
and adding ``WebRequest`` inputs to ``PatternBot.mq5`` would mean new inputs in all
~30 ``.set`` presets - the exact drift that produced several VOID test runs
(see ``changelog.md``). It would also never fire inside the Strategy Tester.

So nothing in the EA changes. This module polls the running terminal through the
``MetaTrader5`` package, which catches **both** kinds of entry:

* market fills (``SendOrder``) - the EA logs those as ``ORDER_FILLED``;
* SNIPE limit fills (``PlaceSnipePending``) - the EA logs only ``PENDING_SET``,
  so an ``ORDER_FILLED``-only watcher would miss every SNIPE entry.

Everything the operator asked for comes from the position itself (volume, side,
price_open, sl, tp, ticket, magic) plus an optional *reason* composed from the
EA's own CSV event rows (``VOTE`` / ``DECISION`` / ``PENDING_SET`` / ``NEWS_SCORE``
/ ``HIGH_CONVICTION`` / ``HEDGE_TRIGGER``).

Run from the project root::

    .\\venv\\Scripts\\python.exe -m brain.notify.open_orders --selftest
    .\\venv\\Scripts\\python.exe -m brain.notify.open_orders --once
    .\\venv\\Scripts\\python.exe -m brain.notify.open_orders --loop --interval 5
    .\\venv\\Scripts\\python.exe -m brain.notify.open_orders --loop --channel callmebot

Channels (implemented in ``brain/gateway/channels.py``):

    stdout      print only - default, sends nothing
    webhook     POST to the VPS gateway (recommended: secrets stay off this PC)
    callmebot   free personal WhatsApp bridge, direct from this PC
    twilio      Twilio WhatsApp (sandbox or production)
    meta        official WhatsApp Cloud API

Preferred deployment: run ``brain.gateway.wa_service`` on the VPS, then::

    .\\venv\\Scripts\\python.exe -m brain.notify.open_orders --loop ^
        --channel webhook --webhook-url https://your-vps/notify --webhook-token <secret>

Failures are never fatal: a channel error is printed and the ticket is **not**
marked as sent, so the next poll retries it.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]            # MQL5/Scripts/Python
MQL5_ROOT = ROOT.parents[1]                           # MQL5

# Load local .env (gitignored) for WA_WEBHOOK_URL/TOKEN etc. (optional).
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass
DEFAULT_LOG = MQL5_ROOT / "Files" / "PatternBot_DemoForward.csv"
DEFAULT_STATE = Path(__file__).resolve().parent / "state.json"

try:
    from .bot_labels import WATCH_MAGICS, bot_open_label
except ImportError:                                     # run from another cwd
    sys.path.insert(0, str(ROOT))
    from brain.notify.bot_labels import WATCH_MAGICS, bot_open_label

MAGIC_LAYERS = {
    123456: "CORE", 123457: "SCALP", 123458: "HEDGE",
    223460: "HARMONIC", 223461: "HARMONIC", 223462: "VOLUME",
}
DEFAULT_MAGICS = WATCH_MAGICS

TS_FORMAT = "%Y.%m.%d %H:%M:%S"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _utc_naive(epoch: float) -> datetime:
    """Server time is stored as a plain epoch; render it without local shifting."""
    return datetime.fromtimestamp(epoch, tz=timezone.utc).replace(tzinfo=None)


def _num(text: str, fallback: float = 0.0) -> float:
    try:
        return float(str(text).replace(",", "."))
    except (TypeError, ValueError):
        return fallback


def _layer(magic: int) -> str:
    return MAGIC_LAYERS.get(int(magic), f"MAGIC_{magic}")


def _side(pos_type: int) -> str:
    # MT5: 0 = POSITION_TYPE_BUY, 1 = POSITION_TYPE_SELL
    return "BUY" if int(pos_type) == 0 else "SELL"


# --------------------------------------------------------------------------- #
# CSV reason context
# --------------------------------------------------------------------------- #
@dataclass
class Context:
    """EA event rows near a fill, used to explain *why* it happened."""

    vote: dict[str, tuple[datetime, float, int]]   # tf -> (time, p, vote)
    decision: tuple[datetime, list[str]] | None
    pending: tuple[datetime, list[str]] | None
    news: tuple[datetime, list[str]] | None
    conviction: tuple[datetime, list[str]] | None
    hedge: tuple[datetime, list[str]] | None


def read_rows(log_path: Path, tail_bytes: int = 400_000) -> list[list[str]] | None:
    """Return parsed CSV rows, or ``None`` when the file cannot be read.

    While the EA is attached it holds the CSV with FILE_SHARE_WRITE only, so a
    second process gets ``PermissionError``. ``None`` means "unavailable", which
    is different from ``[]`` ("readable, but no events yet").

    The EA opens the log without ``FILE_ANSI``, so MQL5 writes **UTF-16 LE with a
    BOM**; a tail seek can land on an odd byte, hence the alignment fix-up.
    """
    if not log_path.exists():
        return []
    try:
        with log_path.open("rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            start = max(0, size - tail_bytes)
            fh.seek(start)
            blob = fh.read()
    except OSError:
        return None

    if blob.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in blob[:64]:
        # UTF-16: realign to an even offset before decoding
        if start % 2:
            blob = blob[1:]
        enc = "utf-16-be" if blob.startswith(b"\xfe\xff") else "utf-16-le"
        text = blob.decode(enc, errors="replace")
    elif blob.startswith(b"\xef\xbb\xbf"):
        text = blob.decode("utf-8-sig", errors="replace")
    else:
        for enc in ("utf-8", "cp1252"):
            try:
                text = blob.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            text = blob.decode("utf-8", errors="replace")
    text = text.lstrip("\ufeff").replace("\x00", "")
    lines = text.splitlines()
    if start > 0 and lines:
        lines = lines[1:]              # first line was cut by the tail seek

    rows: list[list[str]] = []
    for row in csv.reader(lines):
        if not row:
            continue
        if row[0] == "event":           # header written by OpenLog()
            continue
        rows.append(row)
    return rows


def _row_time(row: list[str]) -> datetime | None:
    if len(row) < 2:
        return None
    try:
        return datetime.strptime(row[1], TS_FORMAT)
    except ValueError:
        return None


def build_context(rows: list[list[str]], fill_time: datetime,
                  lookback_min: int = 180) -> Context:
    """Collect the EA rows that led to a fill that happened at ``fill_time``."""
    lo = fill_time - timedelta(minutes=lookback_min)
    hi = fill_time + timedelta(seconds=90)      # small clock skew tolerance
    ctx = Context({}, None, None, None, None, None)

    for row in rows:
        ts = _row_time(row)
        if ts is None or ts < lo or ts > hi:
            continue
        name = row[0]
        if name == "VOTE" and len(row) > 3:
            ctx.vote[row[3]] = (ts, _num(row[4], 0.5), int(_num(row[5], 0)))
        elif name == "DECISION":
            ctx.decision = (ts, row)
        elif name == "PENDING_SET":
            ctx.pending = (ts, row)
        elif name == "NEWS_SCORE":
            ctx.news = (ts, row)
        elif name == "HIGH_CONVICTION":
            ctx.conviction = (ts, row)
        elif name == "HEDGE_TRIGGER":
            ctx.hedge = (ts, row)
    return ctx


def _token(row: list[str], prefix: str) -> str | None:
    for cell in row:
        if cell.startswith(prefix):
            return cell[len(prefix):]
    return None


def _dec(text: str | None, digits: int = 3) -> str:
    """The EA writes DoubleToString(x, 6); keep the reason line readable."""
    try:
        return f"{float(text):.{digits}f}"
    except (TypeError, ValueError):
        return str(text or "?")


def reason_text(ctx: Context | None, side: str) -> str:
    """Compact one-line justification, or '' when nothing useful was logged."""
    if ctx is None:
        return ""
    parts: list[str] = []

    if ctx.conviction:
        row = ctx.conviction[1]
        pm30, ph1, pd1 = _token(row, "p_M30="), _token(row, "p_H1="), _token(row, "p_D1=")
        bits = [f"M30 {_dec(pm30)}" if pm30 else "", f"H1 {_dec(ph1)}" if ph1 else "",
                f"D1 {_dec(pd1)}" if pd1 else ""]
        tail = " ".join(b for b in bits if b)
        parts.append(f"HIGH_CONVICTION {row[3]}" + (f" ({tail})" if tail else ""))

    if ctx.hedge:
        row = ctx.hedge[1]
        parts.append(f"hedge {row[3].replace('HEDGE_', '')} "
                     f"loss {_dec(_token(row, 'loss='), 2)}")

    if ctx.decision:
        row = ctx.decision[1]
        direction = row[3] if len(row) > 3 else side
        buy, sell = _token(row, "buy="), _token(row, "sell=")
        votes = ""
        if buy and sell:
            votes = f" {max(buy, sell)}/3" if direction == side else f" buy={buy}/sell={sell}"
        mode = _token(row, "mode=") or ""
        probs = " ".join(
            f"{tf} {_dec(p)}" for tf, (_, p, _v) in sorted(ctx.vote.items())
        )
        line = f"{mode} {direction}{votes}".strip()
        parts.append(line + (f" ({probs})" if probs else ""))
    elif ctx.vote:
        probs = " ".join(f"{tf} {_dec(p)}" for tf, (_, p, _v) in sorted(ctx.vote.items()))
        parts.append(f"votes {probs}")

    if ctx.pending:
        row = ctx.pending[1]
        price = row[4] if len(row) > 4 else "?"
        mid = _token(row, "mid=")
        parts.append(f"limit {price}" + (f" (mid {mid})" if mid else ""))

    if ctx.news:
        row = ctx.news[1]
        # LogRow order after event,time,symbol: a=layer(3) b=p_tech(4)
        # c=f(5) d=blended(6) e=used(7) f=NORMAL/HIGH(8)
        factor, blended, used = row[5], row[6], row[7]
        if used and used != "0":
            parts.append(f"news {_dec(blended)} (f {_dec(factor)})")

    return " | ".join(p for p in parts if p)


# --------------------------------------------------------------------------- #
# message
# --------------------------------------------------------------------------- #
def format_message(pos, reason: str = "", account: int | None = None,
                   digits: int = 2, bot: str | None = None) -> str:
    """Build the WhatsApp body: '<Bot> bot open', lot, side, open, SL, TP, ticket, reason."""
    side = _side(pos.type)
    open_px = float(pos.price_open)
    sl, tp = float(pos.sl), float(pos.tp)
    lot = float(pos.volume)
    layer = _layer(pos.magic)
    when = _utc_naive(pos.time).strftime(TS_FORMAT)

    lines = [bot_open_label(getattr(pos, "magic", None), bot)]
    if account:
        lines[0] += f" | {account}"
    lines.append(f"{pos.symbol}  {side}  {lot:.2f}")
    lines.append(f"open  {open_px:.{digits}f}")
    if sl > 0:
        lines.append(f"SL    {sl:.{digits}f}   ({abs(open_px - sl):.{digits}f})")
    else:
        lines.append("SL    -")
    if tp > 0:
        lines.append(f"TP    {tp:.{digits}f}   ({abs(tp - open_px):.{digits}f})")
    else:
        lines.append("TP    -")
    head = f"ticket {pos.ticket} | {layer}"
    if sl > 0 and tp > 0:
        risk = abs(open_px - sl)
        reward = abs(tp - open_px)
        if risk > 0:
            head += f" | R:R 1:{reward / risk:.2f}"
    lines.append(head)
    if reason:
        lines.append(f"reason: {reason}")
    lines.append(when)
    return "\n".join(lines)


def format_startup_message(info, args) -> str:
    """Startup/config message sent once on watcher init."""
    when = datetime.now(timezone.utc).strftime(TS_FORMAT)
    login = getattr(info, "login", args.account_label or "?")
    server = getattr(info, "server", "") or ""
    name = getattr(info, "name", "") or ""
    company = getattr(info, "company", "") or ""
    currency = getattr(info, "currency", "") or ""
    balance = getattr(info, "balance", None)
    equity = getattr(info, "equity", None)

    lines = ["Pattern / Harmonic / Volume bot open | WATCHER START"]
    if args.account_label:
        lines[0] += f" | {args.account_label}"
    acct = str(login)
    if server:
        acct += f" ({server})"
    lines.append(f"account  {acct}")
    if name:
        lines.append(f"name     {name}")
    if company:
        lines.append(f"broker   {company}")
    if balance is not None and equity is not None:
        money = f"{float(balance):.2f}"
        if currency:
            money += f" {currency}"
        lines.append(f"balance  {money}  equity {float(equity):.2f}")
    if args.mode:
        lines.append(f"mode     {args.mode}")
    lines.append(f"magics   {','.join(str(m) for m in args.magics)}")
    lines.append(f"log      {args.log}")
    lines.append(f"channel  {args.channel}")
    lines.append(when)
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# channels - delegated to brain/gateway/channels.py (same code the VPS runs)
# --------------------------------------------------------------------------- #
try:
    from brain.gateway.channels import CHANNELS, SendError, send_webhook
except ImportError:                                     # run from another cwd
    sys.path.insert(0, str(ROOT))
    from brain.gateway.channels import CHANNELS, SendError, send_webhook


def deliver(text: str, args) -> None:
    """Route one message. CLI webhook URL/token override the environment."""
    if args.channel == "webhook" and (args.webhook_url or args.webhook_token):
        send_webhook(text, url=args.webhook_url, token=args.webhook_token)
        return
    CHANNELS[args.channel](text)


def _heartbeat_url(args) -> str:
    url = (getattr(args, "heartbeat_url", None) or "").strip()
    if url:
        return url
    # Derive from the gateway notify URL when possible.
    base = (getattr(args, "webhook_url", None) or os.environ.get("WA_WEBHOOK_URL") or "").strip()
    if base.endswith("/notify"):
        return base[: -len("/notify")] + "/heartbeat"
    return ""


def send_heartbeat(args, info, *, status: str = "ok") -> bool:
    """POST a liveness heartbeat to the VPS gateway. Best-effort, never raises."""
    url = _heartbeat_url(args)
    if not url:
        return False
    token = (getattr(args, "heartbeat_token", None)
             or getattr(args, "webhook_token", None)
             or os.environ.get("WA_WEBHOOK_TOKEN")
             or os.environ.get("WA_GATEWAY_TOKEN")
             or "").strip()
    if not token:
        print("heartbeat skipped: missing token (set --webhook-token / WA_WEBHOOK_TOKEN)")
        return False
    payload = {
        "node": str(getattr(info, "login", args.account_label or "default")),
        "account": str(getattr(info, "login", args.account_label or "")),
        "account_name": str(getattr(info, "name", "") or ""),
        "server": str(getattr(info, "server", "") or ""),
        "host": os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or "",
        "mode": args.mode or "",
        "magics": list(args.magics),
        "status": status,
        "channel": args.channel,
        "time": datetime.now(timezone.utc).strftime(TS_FORMAT),
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()
            ok = 200 <= resp.status < 300
    except Exception as exc:  # noqa: BLE001 - heartbeat must never crash watcher
        print(f"heartbeat failed: {exc}")
        return False
    if not ok:
        print(f"heartbeat failed: HTTP status not ok")
        return False
    return True


# --------------------------------------------------------------------------- #
# state
# --------------------------------------------------------------------------- #
def load_state(path: Path) -> set[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {str(t) for t in data.get("sent", [])}
    except (OSError, ValueError):
        return set()


def save_state(path: Path, sent: set[str]) -> None:
    tickets = sorted(sent, key=lambda t: int(t) if t.isdigit() else 0)[-2000:]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"sent": tickets, "updated": time.time()},
                              indent=1), encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# MT5 session
# --------------------------------------------------------------------------- #
def open_terminal(account: int | None = None):
    try:
        import MetaTrader5 as mt5
    except ImportError as exc:      # pragma: no cover - environment guard
        raise SystemExit("MetaTrader5 package missing - run this from .\\venv, "
                         "not .venv-lora") from exc

    # Attach to the terminal that is ALREADY running and logged in.
    # Do NOT pass a hardcoded install path by default: on a second PC that path
    # can point to a different/stale install, so initialize(path) launches a
    # fresh terminal that asks for login again. Only use an explicit path when
    # the operator sets MT5_TERMINAL_PATH in watcher.env.ps1.
    path = os.environ.get("MT5_TERMINAL_PATH") or None
    if path:
        path = path.strip().strip('"').strip("'")

    ok = mt5.initialize(path) if path else mt5.initialize()
    if not ok:
        raise SystemExit(f"mt5.initialize failed: {mt5.last_error()}")

    # At logon the terminal may still be starting; retry briefly before giving up.
    info = mt5.account_info()
    for _ in range(12):
        if info is not None:
            break
        time.sleep(5)
        info = mt5.account_info()
    if info is None:
        mt5.shutdown()
        raise SystemExit("terminal is running but not logged in after 60s "
                         "(account_info() is None) - log into the demo account in MT5")
    if account and int(info.login) != int(account):
        mt5.shutdown()
        raise SystemExit(f"connected to {info.login}, expected {account}")
    print(f"attached to running MT5 terminal: account {info.login} ({info.server}) "
          "- no login performed by watcher")
    return mt5, info


def positions_by_ticket(mt5, magics: tuple[int, ...]) -> dict[int, object]:
    raw = mt5.positions_get() or ()
    out = {}
    for pos in raw:
        if magics and int(pos.magic) not in magics:
            continue
        out[int(pos.ticket)] = pos
    return out


# --------------------------------------------------------------------------- #
# core loop
# --------------------------------------------------------------------------- #
def poll_once(mt5, args, sent: set[str]) -> int:
    current = positions_by_ticket(mt5, args.magics)
    fresh = [t for t in current if str(t) not in sent]
    if not fresh:
        return 0

    rows: list[list[str]] | None = None
    if not args.no_reason:
        rows = read_rows(Path(args.log))
        if rows is None and not getattr(args, "_warned_busy", False):
            print("note: CSV is locked by the running EA (write-share only) - "
                  "sending position details without the reason line; see "
                  "brain/gateway/README.md")
            args._warned_busy = True

    delivered = 0
    for ticket in sorted(fresh):
        pos = current[ticket]
        reason = ""
        if rows:
            ctx = build_context(rows, _utc_naive(pos.time),
                                lookback_min=args.reason_lookback)
            reason = reason_text(ctx, _side(pos.type))
        text = format_message(pos, reason, account=args.account_label,
                              digits=args.digits)
        try:
            deliver(text, args)
        except SendError as exc:
            print(f"[{ticket}] send failed: {exc}")
            continue
        sent.add(str(ticket))
        delivered += 1
    if delivered:
        save_state(Path(args.state), sent)
    return delivered


def prime(mt5, args, sent: set[str]) -> None:
    current = positions_by_ticket(mt5, args.magics)
    sent.update(str(t) for t in current)
    save_state(Path(args.state), sent)
    print(f"primed {len(current)} open position(s) without notifying")


def selftest(args) -> int:
    """Format sample '<Bot> bot open' messages for all three bots."""
    class _Pos:
        ticket = 210012345
        symbol = "XAUUSD"
        type = 1
        volume = 0.10
        price_open = 4201.35
        sl = 4211.35
        tp = 4171.35
        magic = 123456
        time = datetime(2026, 12, 9, 11, 20, 3, tzinfo=timezone.utc).timestamp()

    rows = read_rows(Path(args.log))
    if rows is None:
        print(f"csv: {args.log} is locked by the running EA - reason unavailable")
        rows = []
    else:
        print(f"csv rows read: {len(rows)} ({args.log})")
    ctx = build_context(rows, _utc_naive(_Pos.time), lookback_min=args.reason_lookback)
    reason = reason_text(ctx, _side(_Pos.type))
    print(f"--- reason {'found' if reason else 'empty (no nearby EA rows)'} ---")
    for bot, magic in (("pattern", 123456), ("harmonic", 223461), ("volume", 223462)):
        pos = _Pos()
        pos.magic = magic
        pos.ticket = 210012345 + magic - 123456
        msg = format_message(pos, reason, account=args.account_label or "SELFTEST",
                             digits=args.digits, bot=bot)
        print(f"--- {bot} message ---")
        print(msg)
        if args.send_test:
            try:
                deliver(msg, args)
            except SendError as exc:
                print(f"delivery FAILED via {args.channel}: {exc}")
                return 1
            print(f"delivery OK via {args.channel}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Send a WhatsApp/other '<Bot> bot open' notification for each "
                    "Pattern/Harmonic/Volume position as it opens (no PatternBot changes).")
    ap.add_argument("--once", action="store_true", help="check once and exit")
    ap.add_argument("--loop", action="store_true", help="poll until Ctrl+C")
    ap.add_argument("--interval", type=float, default=5.0,
                    help="seconds between polls in --loop (default 5)")
    ap.add_argument("--channel", default=os.environ.get("WA_CHANNEL", "stdout"),
                    choices=sorted(CHANNELS))
    ap.add_argument("--log", default=str(DEFAULT_LOG),
                    help="EA CSV used to build the reason (default: %(default)s)")
    ap.add_argument("--state", default=str(DEFAULT_STATE),
                    help="dedupe file (default: %(default)s)")
    ap.add_argument("--magic", default=",".join(str(m) for m in DEFAULT_MAGICS),
                    help="comma-separated magics to watch (default: Pattern + Harmonic)")
    ap.add_argument("--account", type=int, default=None,
                    help="required MT5 login; refuses to run on another account")
    ap.add_argument("--account-label", default=None,
                    help="text shown in the message header (default: login)")
    ap.add_argument("--digits", type=int, default=2, help="price decimals (XAUUSD=2)")
    ap.add_argument("--reason-lookback", type=int, default=180,
                    help="minutes of CSV history searched for a reason")
    ap.add_argument("--no-reason", action="store_true",
                    help="send position details only, skip the reason line")
    ap.add_argument("--prime", action="store_true",
                    help="mark already-open positions as sent, then continue")
    ap.add_argument("--selftest", action="store_true",
                    help="print a sample message from a fake position; no MT5, no send")
    ap.add_argument("--send-test", action="store_true",
                    help="with --selftest: actually deliver the sample message")
    ap.add_argument("--webhook-url", default=None,
                    help="VPS gateway URL, e.g. https://vps.example.com/notify "
                         "(overrides WA_WEBHOOK_URL)")
    ap.add_argument("--webhook-token", default=None,
                    help="shared secret for the gateway (overrides WA_WEBHOOK_TOKEN)")
    ap.add_argument("--notify-start", action="store_true",
                    help="send one config/startup message on init (account, magics, mode)")
    ap.add_argument("--mode", default=None,
                    help="mode label included in the startup message, e.g. SNIPE")
    ap.add_argument("--heartbeat", action="store_true",
                    help="send liveness heartbeats to the VPS gateway (/heartbeat)")
    ap.add_argument("--heartbeat-url", default=os.environ.get("WA_HEARTBEAT_URL"),
                    help="heartbeat endpoint (default: derived from --webhook-url .../heartbeat)")
    ap.add_argument("--heartbeat-token", default=os.environ.get("WA_HEARTBEAT_TOKEN"),
                    help="token for heartbeat endpoint (default: webhook token)")
    ap.add_argument("--heartbeat-interval", type=float, default=60.0,
                    help="seconds between heartbeats in --loop (default 60)")
    args = ap.parse_args(argv)

    if not args.once and not args.loop and not args.selftest:
        args.once = True
    args.magics = tuple(int(m) for m in str(args.magic).replace(" ", "").split(",") if m)

    if args.selftest:
        return selftest(args)

    path = Path(args.log)
    if not path.exists():
        print(f"warning: CSV log not found yet: {path}")

    mt5, info = open_terminal(args.account)
    if args.account_label is None:
        args.account_label = str(info.login)
    sent = load_state(Path(args.state))

    if args.notify_start:
        msg = format_startup_message(info, args)
        try:
            deliver(msg, args)
            print(f"startup config sent via {args.channel}")
        except SendError as exc:
            print(f"startup config send failed: {exc}")

    hb_url = _heartbeat_url(args)
    if args.heartbeat and not hb_url:
        print("heartbeat enabled but no URL resolved (pass --heartbeat-url or --webhook-url)")
    if args.heartbeat and hb_url:
        ok = send_heartbeat(args, info, status="init")
        print(f"heartbeat init {'sent' if ok else 'FAILED'} -> {hb_url}")

    last_hb = time.monotonic()
    try:
        if args.prime:
            prime(mt5, args, sent)
        if args.once:
            n = poll_once(mt5, args, sent)
            if args.heartbeat and hb_url:
                send_heartbeat(args, info, status="once")
            print(f"checked {info.login}: {n} new position(s) notified via {args.channel}")
            return 0

        print(f"watching {info.login} every {args.interval:g}s via {args.channel} "
              f"(magics {args.magics}) - Ctrl+C to stop")
        while True:
            try:
                poll_once(mt5, args, sent)
            except SendError as exc:
                print(f"send error: {exc}")
            if args.heartbeat and hb_url and (time.monotonic() - last_hb) >= max(10.0, args.heartbeat_interval):
                send_heartbeat(args, info, status="ok")
                last_hb = time.monotonic()
            time.sleep(max(0.5, args.interval))
    except KeyboardInterrupt:
        print("\nstopped")
        return 0
    finally:
        try:
            mt5.shutdown()
        except Exception:                                  # noqa: BLE001
            pass


if __name__ == "__main__":
    sys.exit(main())
