"""WhatsApp gateway for the VPS: one token-protected endpoint the trading PC posts to.

The trading PC (or anything else) sends::

    POST /notify
    Authorization: Bearer <WA_GATEWAY_TOKEN>
    Content-Type: application/json

    {"text": "PatternBot OPEN\\n...", "key": "ticket-210012345"}

or, letting the server format it::

    {"order": {"symbol": "XAUUSD", "side": "SELL", "lot": 0.1,
               "open": 4201.35, "sl": 4211.35, "tp": 4171.35,
               "ticket": 210012345, "magic": 123456, "reason": "SNIPE SELL 3/3"}}

Reply: ``{"ok": true, "sent": true, "provider": "callmebot"}``

Design notes
------------
* **Stdlib only** - ``http.server`` + ``urllib``. The VPS (CPU, ~2 GB) needs no
  pip installs just to forward messages, and this never touches the trading path.
* **Fail closed** - no ``WA_GATEWAY_TOKEN`` means the process refuses to start, so
  an open relay cannot happen by accident.
* **Idempotent** - a repeated ``key`` (or ``Idempotency-Key`` header) within the
  TTL is answered ``duplicate: true`` and not re-sent. Protects against watcher
  restarts and retries.
* **Rate limited** - ``--max-per-min`` caps deliveries so a loop bug cannot get
  your WhatsApp number banned.

Run::

    set WA_GATEWAY_TOKEN=<long random string>
    set WA_CHANNEL=whatsapp_js          # local Node sidecar, QR-paired (recommended)
    set WA_JS_TOKEN=<same secret as the sidecar>
    python -m brain.gateway.wa_service --host 0.0.0.0 --port 8080

    set WA_CHANNEL=callmebot            # or a hosted provider
    set WA_CALLMEBOT_PHONE=+62812xxxx
    set WA_CALLMEBOT_KEY=123456
    python -m brain.gateway.wa_service --host 0.0.0.0 --port 8080

    # local smoke test, no WhatsApp account needed:
    python -m brain.gateway.wa_service --dry-run --token dev --port 8099
    curl -s -X POST http://127.0.0.1:8099/notify -H "Authorization: Bearer dev" ^
         -H "Content-Type: application/json" -d "{\"text\":\"hello\"}"

Deploy notes are in ``brain/gateway/README.md`` (systemd + Caddy/Tailscale).
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .channels import CHANNELS, SendError, env
from .messages import format_order

MAX_BODY = 8 * 1024
IDEMPOTENCY_TTL = 24 * 3600
VERSION = "1.1"


class GatewayState:
    """Per-process config plus in-memory dedupe / rate-limit / heartbeat state."""

    def __init__(self, provider: str, token: str, allow_ips: tuple[str, ...],
                 max_per_min: int, heartbeat_timeout: int = 120,
                 heartbeat_recover_notify: bool = True,
                 heartbeat_notify_init: bool = False):
        self.provider = provider
        self.token = token
        self.allow_ips = allow_ips
        self.max_per_min = max_per_min
        self.recent: deque[float] = deque()
        self.seen: dict[str, float] = {}
        self.sent = 0
        self.failed = 0
        self.heartbeat_timeout = max(0, int(heartbeat_timeout))
        self.heartbeat_recover_notify = heartbeat_recover_notify
        self.heartbeat_notify_init = heartbeat_notify_init
        self._lock = threading.Lock()
        # node_id -> {last_seen, dead_alerted, payload}
        self.nodes: dict[str, dict] = {}

    # -- rate limit ------------------------------------------------------- #
    def rate_ok(self) -> bool:
        if self.max_per_min <= 0:
            return True
        now = time.time()
        while self.recent and now - self.recent[0] > 60:
            self.recent.popleft()
        if len(self.recent) >= self.max_per_min:
            return False
        self.recent.append(now)
        return True

    # -- idempotency ------------------------------------------------------ #
    def is_duplicate(self, key: str) -> bool:
        if not key:
            return False
        now = time.time()
        with self._lock:
            for old, started in list(self.seen.items()):
                if now - started > IDEMPOTENCY_TTL:
                    del self.seen[old]
            if key in self.seen:
                return True
            self.seen[key] = now
            return False

    # -- heartbeat watchdog ------------------------------------------------ #
    def heartbeat(self, node: str, payload: dict) -> dict:
        """Record a PC heartbeat/init. Returns event: init|recovered|ok."""
        now = time.time()
        node = (node or "default").strip() or "default"
        with self._lock:
            cur = self.nodes.get(node)
            status = str(payload.get("status") or "").lower()
            was_dead = bool(cur and cur.get("dead_alerted"))
            is_new = cur is None
            self.nodes[node] = {
                "last_seen": now,
                "dead_alerted": False,
                "payload": payload,
            }
            if was_dead:
                event = "recovered"
            elif is_new or status in ("init", "start", "startup"):
                event = "init"
            else:
                event = "ok"
        return {"event": event, "node": node, "at": now, "was_dead": was_dead}

    def stale_nodes(self) -> list[dict]:
        """Nodes whose heartbeat expired and have not been alerted yet."""
        if self.heartbeat_timeout <= 0:
            return []
        now = time.time()
        out = []
        with self._lock:
            for node, info in self.nodes.items():
                age = now - float(info.get("last_seen", 0))
                if age > self.heartbeat_timeout and not info.get("dead_alerted"):
                    info["dead_alerted"] = True
                    payload = dict(info.get("payload") or {})
                    out.append({"node": node, "age": age, "payload": payload})
        return out

    def node_status(self) -> dict:
        now = time.time()
        with self._lock:
            nodes = {}
            for node, info in self.nodes.items():
                last_seen = float(info.get("last_seen", 0))
                age = max(0.0, now - last_seen)
                dead = age > self.heartbeat_timeout if self.heartbeat_timeout > 0 else False
                nodes[node] = {
                    "last_seen": datetime.fromtimestamp(last_seen, tz=timezone.utc).strftime("%Y.%m.%d %H:%M:%S"),
                    "age_sec": int(age),
                    "dead": dead,
                    "dead_alerted": bool(info.get("dead_alerted")),
                    "account": (info.get("payload") or {}).get("account"),
                    "mode": (info.get("payload") or {}).get("mode"),
                    "status": (info.get("payload") or {}).get("status"),
                }
            return nodes


def _log(msg: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"{stamp} {msg}", flush=True)


def format_heartbeat_message(payload: dict, result: dict) -> str:
    node = result.get("node") or payload.get("account") or "default"
    event = result.get("event")
    status = str(payload.get("status") or ("init" if event == "init" else "online"))
    account = payload.get("account") or node
    mode = payload.get("mode") or "-"
    host = payload.get("host") or payload.get("hostname") or "-"
    when = datetime.now(timezone.utc).strftime("%Y.%m.%d %H:%M:%S UTC")
    if event == "recovered":
        title = "PatternBot BOT BACK ONLINE"
        body = "PC heartbeat received again. Watchdog re-armed."
    else:
        title = "PatternBot BOT ONLINE"
        body = "PC heartbeat received during initialization."
    lines = [
        title,
        f"node     {node}",
        f"account  {account}",
        f"mode     {mode}",
        f"host     {host}",
        f"status   {status}",
        body,
        when,
    ]
    return "\n".join(lines)


def format_dead_message(item: dict) -> str:
    payload = item.get("payload") or {}
    node = item.get("node") or payload.get("account") or "default"
    account = payload.get("account") or node
    mode = payload.get("mode") or "-"
    host = payload.get("host") or payload.get("hostname") or "-"
    age = int(item.get("age", 0))
    when = datetime.now(timezone.utc).strftime("%Y.%m.%d %H:%M:%S UTC")
    return "\n".join([
        "PatternBot BOT DEAD / NO HEARTBEAT",
        f"node     {node}",
        f"account  {account}",
        f"mode     {mode}",
        f"host     {host}",
        f"last_seen {age}s ago",
        "Watchdog alert paused until the PC sends a heartbeat again (watcher init/startup).",
        when,
    ])


class Handler(BaseHTTPRequestHandler):
    state: GatewayState
    server_version = f"PATTERNBOT-WA/{VERSION}"

    # quieter default logging; we emit our own line per request
    def log_message(self, fmt: str, *args) -> None:      # noqa: A003
        pass

    # -- helpers ---------------------------------------------------------- #
    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _client_ok(self) -> bool:
        ip = self.client_address[0]
        if self.state.allow_ips and ip not in self.state.allow_ips:
            self._json(403, {"ok": False, "error": "ip not allowed"})
            _log(f"POST {self.path} 403 ip={ip}")
            return False
        return True

    def _token_ok(self) -> bool:
        header = self.headers.get("Authorization", "")
        supplied = header[7:].strip() if header.lower().startswith("bearer ") else ""
        if not supplied:
            supplied = self.headers.get("X-Auth-Token", "").strip()
        if not hmac.compare_digest(supplied, self.state.token):
            self._json(401, {"ok": False, "error": "bad token"})
            _log(f"POST {self.path} 401 ip={self.client_address[0]}")
            return False
        return True

    def _read_json(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self._json(400, {"ok": False, "error": "bad content-length"})
            return None
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            self._json(400, {"ok": False, "error": "body is not JSON"})
            return None
        if not isinstance(payload, dict):
            self._json(400, {"ok": False, "error": "body must be a JSON object"})
            return None
        return payload

    # -- routes ----------------------------------------------------------- #
    def do_GET(self) -> None:                              # noqa: N802
        route = self.path.split("?")[0]
        if route not in ("/health", "/status"):
            self._json(404, {"ok": False, "error": "not found"})
            return
        payload = {
            "ok": True,
            "version": VERSION,
            "provider": self.state.provider,
            "sent": self.state.sent,
            "failed": self.state.failed,
            "time": datetime.now(timezone.utc).strftime("%Y.%m.%d %H:%M:%S"),
        }
        if self.state.heartbeat_timeout > 0:
            payload["heartbeat_timeout_sec"] = self.state.heartbeat_timeout
            payload["nodes"] = self.state.node_status()
        self._json(200, payload)

    def do_POST(self) -> None:                             # noqa: N802
        route = self.path.split("?")[0]
        if route == "/decision":
            self._json(501, {"ok": False,
                             "error": "decision endpoint not deployed yet "
                                      "(PLAN-2026-11-20-04); use /notify"})
            _log("POST /decision 501")
            return
        if route not in ("/notify", "/heartbeat"):
            self._json(404, {"ok": False, "error": "not found"})
            return
        if not self._client_ok() or not self._token_ok():
            return
        payload = self._read_json()
        if payload is None:
            _log(f"POST {route} 400 bad body")
            return

        if route == "/heartbeat":
            node = str(payload.get("node") or payload.get("account") or "default")
            result = self.state.heartbeat(node, payload)
            self._json(200, {"ok": True, "heartbeat": True, **result})
            _log(f"POST /heartbeat 200 node={result['node']} event={result['event']}")
            # On init/recovery, optionally notify the operator (best-effort).
            should_notify = (
                (result["event"] == "recovered" and self.state.heartbeat_recover_notify)
                or (result["event"] == "init" and self.state.heartbeat_notify_init)
            )
            if should_notify:
                text = format_heartbeat_message(payload, result)
                try:
                    CHANNELS[self.state.provider](text)
                    self.state.sent += 1
                    _log(f"heartbeat notify sent event={result['event']} node={result['node']}")
                except SendError as exc:
                    self.state.failed += 1
                    _log(f"heartbeat notify failed event={result['event']} err={exc}")
            return

        text = str(payload.get("text") or "").strip()
        if not text and isinstance(payload.get("order"), dict):
            text = format_order(payload["order"])
        if not text:
            self._json(400, {"ok": False, "error": "need 'text' or 'order'"})
            _log("POST /notify 400 empty text")
            return
        if len(text) > 3500:
            text = text[:3490] + "\n...truncated"

        key = str(payload.get("key") or self.headers.get("Idempotency-Key", ""))
        if self.state.is_duplicate(key):
            self._json(200, {"ok": True, "sent": False, "duplicate": True,
                             "provider": self.state.provider})
            _log(f"POST /notify 200 duplicate key={key}")
            return

        if not self.state.rate_ok():
            self._json(429, {"ok": False, "error": "rate limit reached"})
            _log("POST /notify 429 rate-limited")
            return

        try:
            CHANNELS[self.state.provider](text)
        except SendError as exc:
            self.state.failed += 1
            self._json(502, {"ok": False, "error": str(exc)})
            _log(f"POST /notify 502 provider={self.state.provider} err={exc}")
            return

        self.state.sent += 1
        self._json(200, {"ok": True, "sent": True, "provider": self.state.provider})
        _log(f"POST /notify 200 provider={self.state.provider} key={key or '-'} "
             f"chars={len(text)}")


def start_watchdog(state: GatewayState) -> threading.Thread | None:
    if state.heartbeat_timeout <= 0:
        return None

    def _loop() -> None:
        _log(f"heartbeat watchdog active timeout={state.heartbeat_timeout}s")
        while True:
            time.sleep(min(15, max(2, state.heartbeat_timeout / 3)))
            for item in state.stale_nodes():
                text = format_dead_message(item)
                try:
                    CHANNELS[state.provider](text)
                    state.sent += 1
                    _log(f"watchdog dead alert sent node={item['node']} age={int(item['age'])}s")
                except SendError as exc:
                    # keep dead_alerted=true so we don't spam; operator will see log
                    state.failed += 1
                    _log(f"watchdog dead alert FAILED node={item['node']} err={exc}")

    t = threading.Thread(target=_loop, name="wa-heartbeat-watchdog", daemon=True)
    t.start()
    return t


def build_server(host: str, port: int, provider: str, token: str,
                 allow_ips: tuple[str, ...], max_per_min: int,
                 heartbeat_timeout: int = 120,
                 heartbeat_recover_notify: bool = True,
                 heartbeat_notify_init: bool = False) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"state": GatewayState(
        provider, token, allow_ips, max_per_min,
        heartbeat_timeout=heartbeat_timeout,
        heartbeat_recover_notify=heartbeat_recover_notify,
        heartbeat_notify_init=heartbeat_notify_init)})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="PatternBot WhatsApp gateway (VPS side)")
    ap.add_argument("--host", default=env("WA_HOST") or "127.0.0.1",
                    help="bind address (default 127.0.0.1 - see README before 0.0.0.0)")
    ap.add_argument("--port", type=int, default=int(env("WA_PORT") or 8080))
    ap.add_argument("--provider", default=env("WA_CHANNEL") or "stdout",
                    choices=sorted(CHANNELS))
    ap.add_argument("--token", default=None,
                    help="shared secret (default: WA_GATEWAY_TOKEN); required")
    ap.add_argument("--allow-ip", default=env("WA_ALLOW_IPS"),
                    help="comma-separated client IP allowlist (default: any)")
    ap.add_argument("--max-per-min", type=int,
                    default=int(env("WA_MAX_PER_MIN") or 20))
    ap.add_argument("--heartbeat-timeout", type=int,
                    default=int(env("WA_HEARTBEAT_TIMEOUT") or 120),
                    help="seconds without heartbeat before alerting (0 disables)")
    ap.add_argument("--heartbeat-notify-recovery", action="store_true",
                    default=(env("WA_HEARTBEAT_NOTIFY_RECOVERY") or "1") != "0",
                    help="notify when a dead node heartbeats again (default: on)")
    ap.add_argument("--heartbeat-notify-init", action="store_true",
                    default=(env("WA_HEARTBEAT_NOTIFY_INIT") or "0") == "1",
                    help="notify on init heartbeat (default: off; watcher has --notify-start)")
    ap.add_argument("--dry-run", action="store_true",
                    help="force the stdout provider (no message leaves the host)")
    args = ap.parse_args(argv)

    token = (args.token or env("WA_GATEWAY_TOKEN")).strip()
    if not token:
        print("refusing to start: set WA_GATEWAY_TOKEN or pass --token",
              file=sys.stderr)
        return 2
    provider = "stdout" if args.dry_run else args.provider
    allow = tuple(ip.strip() for ip in (args.allow_ip or "").split(",") if ip.strip())

    if provider != "stdout":
        probe = {"callmebot": ("WA_CALLMEBOT_PHONE", "WA_CALLMEBOT_KEY"),
                 "twilio": ("WA_TWILIO_SID", "WA_TWILIO_TOKEN", "WA_TWILIO_FROM"),
                 "meta": ("WA_META_TOKEN", "WA_META_PHONE_ID"),
                 "webhook": ("WA_WEBHOOK_URL",),
                 "whatsapp_js": ("WA_JS_TOKEN",),
                 "telegram": ("TG_BOT_TOKEN", "TG_CHAT_ID")}.get(provider, ())
        missing = [key for key in probe if not os.environ.get(key, "").strip()]
        if missing:
            print(f"warning: provider '{provider}' missing env: "
                  f"{', '.join(missing)}", file=sys.stderr)
        if provider == "whatsapp_js":
            url = env("WA_JS_URL") or "http://127.0.0.1:3001/send"
            print(f"info: whatsapp_js -> {url} (Node sidecar must be running)",
                  file=sys.stderr)

    server = build_server(args.host, args.port, provider, token, allow,
                          args.max_per_min,
                          heartbeat_timeout=args.heartbeat_timeout,
                          heartbeat_recover_notify=args.heartbeat_notify_recovery,
                          heartbeat_notify_init=args.heartbeat_notify_init)
    start_watchdog(server.RequestHandlerClass.state)
    _log(f"listening on {args.host}:{args.port} provider={provider} "
         f"max/min={args.max_per_min} allow={','.join(allow) or 'any'} "
         f"heartbeat_timeout={args.heartbeat_timeout}s")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _log("stopping")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
