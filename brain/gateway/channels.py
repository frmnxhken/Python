"""Outbound channel implementations, shared by the VPS gateway and the PC watcher.

Every sender takes a plain-text body and raises :class:`SendError` on failure.
Stdlib only (urllib) so the VPS needs no pip installs for WhatsApp delivery.
"""
from __future__ import annotations

import base64
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request


class SendError(RuntimeError):
    """Delivery failed; callers must not mark the message as sent."""


def _warn_insecure_tls() -> None:
    print("WARNING: NOTIFY_TLS_NO_VERIFY=1 - TLS certificate verification is "
          "disabled; set SSL_CERT_FILE to your proxy/CA bundle instead.",
          file=sys.stderr)


def _urlopen(request, timeout: float):
    """urlopen with an opt-in bypass for proxy/AV TLS interception.

    Default: normal verification (and Python honours SSL_CERT_FILE / SSL_CERT_DIR).
    Only when NOTIFY_TLS_NO_VERIFY=1 verification is skipped - useful on PCs where
    an antivirus or corporate proxy injects a self-signed root into the chain.
    In that mode the bot token travels over an unverified TLS connection, so it is
    a last resort, not a default.
    """
    if os.environ.get("NOTIFY_TLS_NO_VERIFY", "").strip() == "1":
        _warn_insecure_tls()
        return urllib.request.urlopen(request, timeout=timeout,
                                      context=ssl._create_unverified_context())
    return urllib.request.urlopen(request, timeout=timeout)


def env(*names: str) -> str:
    """First non-empty environment value among ``names``."""
    for name in names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def _post_json(url: str, payload: dict, headers: dict[str, str],
               timeout: float) -> tuple[int, str]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    for key, value in headers.items():
        req.add_header(key, value)
    try:
        with _urlopen(req, timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SendError(f"unreachable: {exc}") from exc


# --------------------------------------------------------------------------- #
# providers
# --------------------------------------------------------------------------- #
def send_stdout(text: str, timeout: float = 15.0) -> None:
    print(text)
    print("-" * 46)


def send_callmebot(text: str, timeout: float = 15.0) -> None:
    """Free personal bridge. Self-messaging only; the key is tied to one number."""
    phone = env("WA_CALLMEBOT_PHONE", "WA_PHONE")
    key = env("WA_CALLMEBOT_KEY", "WA_APIKEY")
    if not phone or not key:
        raise SendError("set WA_CALLMEBOT_PHONE and WA_CALLMEBOT_KEY")
    url = ("https://api.callmebot.com/whatsapp.php?"
           + urllib.parse.urlencode({"phone": phone, "text": text, "apikey": key}))
    try:
        with _urlopen(url, timeout) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SendError(f"callmebot unreachable: {exc}") from exc
    if status != 200 or "ERROR" in body.upper():
        raise SendError(f"callmebot: {status} {body[:120]}")


def send_twilio(text: str, timeout: float = 15.0) -> None:
    sid = env("WA_TWILIO_SID")
    token = env("WA_TWILIO_TOKEN")
    sender = env("WA_TWILIO_FROM")
    to = env("WA_TO", "WA_PHONE")
    if not (sid and token and sender and to):
        raise SendError("set WA_TWILIO_SID, WA_TWILIO_TOKEN, WA_TWILIO_FROM, WA_TO")
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    payload = urllib.parse.urlencode({
        "From": sender if sender.startswith("whatsapp:") else f"whatsapp:{sender}",
        "To": to if to.startswith("whatsapp:") else f"whatsapp:{to}",
        "Body": text,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
    req.add_header("Authorization", f"Basic {auth}")
    try:
        with _urlopen(req, timeout) as resp:
            resp.read()
            if not 200 <= resp.status < 300:
                raise SendError(f"twilio: HTTP {resp.status}")
    except urllib.error.HTTPError as exc:
        raise SendError(f"twilio: HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SendError(f"twilio unreachable: {exc}") from exc


def send_meta_cloud(text: str, timeout: float = 15.0) -> None:
    """Official WhatsApp Cloud API.

    Business-initiated messages outside the 24-hour customer window are rejected
    unless an approved *template* is used, so plain text only works for replies
    or during an open conversation.
    """
    token = env("WA_META_TOKEN")
    phone_id = env("WA_META_PHONE_ID")
    to = env("WA_TO", "WA_PHONE")
    version = env("WA_META_VERSION") or "v21.0"
    if not (token and phone_id and to):
        raise SendError("set WA_META_TOKEN, WA_META_PHONE_ID, WA_TO")
    url = f"https://graph.facebook.com/{version}/{phone_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": text},
    }
    status, body = _post_json(url, payload, {"Authorization": f"Bearer {token}"},
                              timeout)
    if not 200 <= status < 300:
        raise SendError(f"meta cloud: HTTP {status} {body[:160]}")


def send_webhook(text: str, timeout: float = 15.0,
                 url: str | None = None, token: str | None = None) -> None:
    """POST to any relay; the PC watcher uses this to reach the VPS gateway."""
    url = url or env("WA_WEBHOOK_URL")
    token = token if token is not None else env("WA_WEBHOOK_TOKEN")
    if not url:
        raise SendError("set WA_WEBHOOK_URL or pass --webhook-url")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    status, body = _post_json(url, {"text": text, "source": "patternbot",
                                    "key": _message_key(text)},
                              headers, timeout)
    if not 200 <= status < 300:
        raise SendError(f"webhook: HTTP {status} {body[:160]}")


def send_whatsapp_js(text: str, timeout: float = 25.0) -> None:
    """Deliver through the local Node sidecar (``brain/gateway/whatsapp_js``).

    The sidecar owns the QR-paired WhatsApp Web session; this sender only hands it
    ``{"to", "text"}``. It is loopback-only, so the sidecar must run on the same
    host as the gateway. A 503 means "not paired / reconnecting" - the caller must
    treat that as a failure so the trading PC retries instead of losing the alert.
    """
    url = env("WA_JS_URL") or "http://127.0.0.1:3001/send"
    token = env("WA_JS_TOKEN")
    if not token:
        raise SendError("set WA_JS_TOKEN (must match the Node sidecar)")
    payload: dict[str, str] = {"text": text}
    to = env("WA_JS_TO", "WA_TO")
    if to:
        payload["to"] = to
    status, body = _post_json(url, payload, {"Authorization": f"Bearer {token}"},
                              timeout)
    if not 200 <= status < 300:
        raise SendError(f"whatsapp-js: HTTP {status} {body[:160]}")


def send_telegram(text: str, timeout: float = 15.0) -> None:
    """Send via Telegram Bot API (sendMessage).

    Create a bot with @BotFather to get ``TG_BOT_TOKEN``, then message the bot and
    read your chat id (e.g. https://api.telegram.org/bot<TOKEN>/getUpdates) for
    ``TG_CHAT_ID``. Works for a personal chat, group, or channel.
    """
    token = env("TG_BOT_TOKEN", "TELEGRAM_BOT_TOKEN")
    chat_id = env("TG_CHAT_ID", "TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise SendError("set TG_BOT_TOKEN and TG_CHAT_ID")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }
    status, body = _post_json(url, payload, {}, timeout)
    if status != 200:
        raise SendError(f"telegram: HTTP {status} {body[:160]}")
    # Telegram returns JSON {"ok": true/false, ...}; surface logical failures.
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    if isinstance(data, dict) and not data.get("ok", True):
        raise SendError(f"telegram: {data.get('description', body[:160])}")


def _message_key(text: str) -> str:
    """Stable short hash so the gateway can drop duplicate deliveries."""
    import hashlib
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


CHANNELS = {
    "stdout": send_stdout,
    "callmebot": send_callmebot,
    "twilio": send_twilio,
    "meta": send_meta_cloud,
    "webhook": send_webhook,
    "whatsapp_js": send_whatsapp_js,
    "telegram": send_telegram,
}
