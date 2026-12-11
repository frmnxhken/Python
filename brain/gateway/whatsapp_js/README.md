# WhatsApp sidecar (Node + Baileys)

Keeps a WhatsApp Web session alive and exposes one loopback endpoint,
`POST /send {"to","text"}`, so the Python gateway can deliver PatternBot alerts
through your own number. **This folder is deployed on its own** to
`/opt/patternbot/whatsapp_js`.

Full operational guide (systemd, pairing, security): `../README.md`, section 3.5.

## Install (VPS, Node 20+)

```bash
sudo apt-get install -y nodejs        # or nodesource setup_22.x for a newer build
node --version                        # >= 20

sudo mkdir -p /opt/patternbot/whatsapp_js && sudo cp -r ./. /opt/patternbot/whatsapp_js/
cd /opt/patternbot/whatsapp_js && sudo npm install --omit=dev --no-audit --no-fund
```

## Configure

`/etc/patternbot/wa-js.env` (mode `0600`):

```ini
WA_JS_TOKEN=<same value as WA_JS_TOKEN in the Python gateway>
WA_JS_TO=62812xxxxxxx     # default recipient: digits only, no leading 0, no +
WA_JS_HOST=127.0.0.1      # keep loopback; only the Python gateway talks to it
WA_JS_PORT=3001
WA_JS_AUTH_DIR=/var/lib/patternbot/wa-js
```

## Run and pair

```bash
sudo systemctl enable --now patternbot-wa-js
journalctl -u patternbot-wa-js -f      # scan the QR with WhatsApp > Linked devices
```

Success looks like `connected as 628...@s.whatsapp.net`. The session persists in
`WA_JS_AUTH_DIR`; the QR is a one-time step. If the journal mangles the blocks:

```bash
curl -s -H "Authorization: Bearer $WA_JS_TOKEN" http://127.0.0.1:3001/qr
```

## API

| Route | Behaviour |
|---|---|
| `GET /health` | `{ok, connected, pairing, user, sent, failed, last_error}` — no token (probe) |
| `POST /send` | `{"to"?, "text"}` → `200` sent; `503` unpaired/reconnecting; `504` timeout; `400` bad request |
| `GET /qr` | current pairing code as JSON (empty once paired) |
| `POST /logout` | unlink the device; delete `WA_JS_AUTH_DIR` and restart to re-pair |

`to` accepts `62812...`, `+62812...`, or a full `...@s.whatsapp.net` / group jid.
A leading `0` is rejected on purpose — guessing a country code would message a stranger.

## Why Baileys

`@whiskeysockets/baileys` (pinned `7.2.0`) speaks the WhatsApp Web websocket protocol
directly: no Chromium, no Puppeteer, ~80–120 MB RSS. `whatsapp-web.js` would fit the
same `/send` contract — swapping it means replacing `server.js` only.

## Notes

- Unpaired or reconnecting ⇒ `503`, so the Python gateway answers `502` and the PC
  watcher retries instead of losing the alert. There is no queue.
- `auth/` holds WhatsApp credentials: gitignored, `0600`, never copied off the VPS.
- Unofficial library ⇒ your number is linked as a device under WhatsApp's terms.
  Fine for low-volume self-alerts; `WA_CHANNEL=meta` (official Cloud API) is the
  zero-risk alternative and needs no change outside the Python gateway.
- `WA_JS_INSECURE_DEV=1` allows starting without a token — local throwaway tests only.
