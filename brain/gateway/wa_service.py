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
import time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .channels import CHANNELS, SendError, env
from .messages import format_order

MAX_BODY = 8 * 1024
IDEMPOTENCY_TTL = 24 * 3600
VERSION = "1.0"


class GatewayState:
    """Per-process config plus in-memory dedupe / rate-limit state."""

    def __init__(self, provider: str, token: str, allow_ips: tuple[str, ...],
                 max_per_min: int):
        self.provider = provider
        self.token = token
        self.allow_ips = allow_ips
        self.max_per_min = max_per_min
        self.recent: deque[float] = deque()
        self.seen: dict[str, float] = {}
        self.sent = 0
        self.failed = 0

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
        for old, started in list(self.seen.items()):
            if now - started > IDEMPOTENCY_TTL:
                del self.seen[old]
        if key in self.seen:
            return True
        self.seen[key] = now
        return False


def _log(msg: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"{stamp} {msg}", flush=True)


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
        if self.path.split("?")[0] != "/health":
            self._json(404, {"ok": False, "error": "not found"})
            return
        self._json(200, {
            "ok": True,
            "version": VERSION,
            "provider": self.state.provider,
            "sent": self.state.sent,
            "failed": self.state.failed,
            "time": datetime.now(timezone.utc).strftime("%Y.%m.%d %H:%M:%S"),
        })

    def do_POST(self) -> None:                             # noqa: N802
        route = self.path.split("?")[0]
        if route == "/decision":
            self._json(501, {"ok": False,
                             "error": "decision endpoint not deployed yet "
                                      "(PLAN-2026-11-20-04); use /notify"})
            _log("POST /decision 501")
            return
        if route != "/notify":
            self._json(404, {"ok": False, "error": "not found"})
            return
        if not self._client_ok() or not self._token_ok():
            return
        payload = self._read_json()
        if payload is None:
            _log("POST /notify 400 bad body")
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


def build_server(host: str, port: int, provider: str, token: str,
                 allow_ips: tuple[str, ...], max_per_min: int) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"state": GatewayState(
        provider, token, allow_ips, max_per_min)})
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
                          args.max_per_min)
    _log(f"listening on {args.host}:{args.port} provider={provider} "
         f"max/min={args.max_per_min} allow={','.join(allow) or 'any'}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _log("stopping")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
