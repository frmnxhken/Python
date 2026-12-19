# WhatsApp gateway + open-order notifications

Two small pieces, no EA changes:

```
[Windows PC]                                          [VPS]                     [Phone]
 MT5 + PatternBot.mq5
   (validated baseline, untouched)
        |
 brain/notify/open_orders.py   --HTTP POST /notify-->  brain/gateway/wa_service.py  --> WhatsApp
   polls positions via MetaTrader5                      owns the provider secret
   formats lot / side / open / SL / TP / reason         token + rate limit + dedupe
                                                          |
                                                          +--> whatsapp_js/server.js (Node + Baileys, QR-paired)
```

Why the split: the VPS is always on and already trusted, so it holds the WhatsApp
credential. The trading PC only ever sends a text blob, and a compromised PC cannot
spend your WhatsApp quota beyond the rate limit. The same VPS can later host the
`/decision` endpoint from `PLAN-2026-11-20-04` (the route exists and currently
answers `501`).

Nothing here touches `PatternBot.mq5`, the frozen model `52cb3372828cca11`, the
presets, or any parity gate.

**Two ways to reach WhatsApp** — pick one with `WA_CHANNEL`:

| `WA_CHANNEL` | What it needs | When to use it |
|---|---|---|
| `whatsapp_js` | the local Node sidecar below, paired once by QR | **recommended**: your own number, no per-message fee, no third party |
| `callmebot` / `twilio` / `meta` | an account + API key | you prefer a hosted provider or need a business number |


---

## 1. What gets sent

One message per **filled** position, both kinds:

| Entry type | Where it comes from |
|---|---|
| market order (`SendOrder`) | EA logs `ORDER_FILLED` |
| SNIPE / scalp **limit** fill (`PlaceSnipePending`) | EA logs only `PENDING_SET`, so an `ORDER_FILLED`-only watcher would miss it |

That is why the watcher polls `positions_get()` instead of parsing the CSV: it is
the only source that sees both.

```
PatternBot OPEN | 94029677
XAUUSD  SELL  0.10
open  4201.35
SL    4211.35   (10.00)
TP    4171.35   (30.00)
ticket 210012345 | CORE | R:R 1:3.00
reason: SNIPE SELL 3/3 (D1 0.434 H1 0.451 M30 0.446) | limit 4201.20 | news 0.61 (f 0.35)
2026.12.09 11:20:03
```

The `reason` line is **optional and best-effort**: it is composed from the EA's own
`VOTE` / `DECISION` / `PENDING_SET` / `NEWS_SCORE` / `HIGH_CONVICTION` /
`HEDGE_TRIGGER` rows within `--reason-lookback` minutes. Use `--no-reason` to drop it.

### Known limitation - locked CSV

While the EA is attached it holds `MQL5\Files\<LogFileName>` open with
`FILE_WRITE|FILE_CSV|FILE_SHARE_WRITE`, and MT5 does **not** grant read sharing.
A second process therefore gets `Permission denied`, so during live operation the
watcher sends position details **without** the reason line (it prints this note
once). This is the same lock that has always forced operators to copy the CSV
between tester runs.

Fix (optional, needs your approval): add `FILE_SHARE_READ` to `OpenLog()` in
`PatternBot.mq5` line ~631 -

```mql5
log_handle = FileOpen(LogFileName,
                      FILE_WRITE|FILE_CSV|FILE_SHARE_READ|FILE_SHARE_WRITE);
```

No new inputs, no trading-logic change, presets stay valid - but it **is** a
recompile, so the demo-forward instance must be detached and re-attached, and its
CSV restarts. Without it, `reason` only works when the EA is stopped.

---

## 2. Local smoke test (no account, no VPS)

```powershell
# terminal A - gateway that prints instead of sending
.\venv\Scripts\python.exe -m brain.gateway.wa_service --dry-run --token dev --port 8099

# terminal B
.\venv\Scripts\python.exe -m brain.notify.open_orders --selftest
.\venv\Scripts\python.exe -m brain.notify.open_orders --selftest --send-test `
    --channel webhook --webhook-url http://127.0.0.1:8099/notify --webhook-token dev
```

`--selftest` never touches MT5 or a channel. `--send-test` adds the delivery hop.

To exercise the JS sidecar without pairing (it starts, answers `/health`, prints a
QR and refuses to send):

```powershell
$env:WA_JS_TOKEN = "dev"
$env:WA_JS_AUTH_DIR = "$env:TEMP\wa-js-auth"
node brain\gateway\whatsapp_js\server.js
# other terminal:
curl -s http://127.0.0.1:3001/health
```

---

## 3. VPS deployment

### 3.1 Copy the code

```bash
sudo adduser --system --group --home /opt/patternbot patternbot
# from the PC, project root:
scp -r brain/gateway user@vps:/tmp/wa-gateway
ssh user@vps 'sudo mkdir -p /opt/patternbot && sudo cp -r /tmp/wa-gateway /opt/patternbot/gateway && sudo chown -R patternbot:patternbot /opt/patternbot'
```

Only `brain/gateway/` is needed (`channels.py`, `messages.py`, `wa_service.py`,
`__init__.py`). Stdlib only - **no pip install, no venv**. If you use
`WA_CHANNEL=whatsapp_js`, also copy `brain/gateway/whatsapp_js/` (Node, section 3.5).

### 3.2 Environment file

`/etc/patternbot/wa.env` (mode `0600`, owner `patternbot`):

```ini
WA_GATEWAY_TOKEN=<64 hex chars - see below>
WA_CHANNEL=whatsapp_js
WA_JS_TOKEN=<32+ random chars - sidecar must use the same value>
WA_JS_URL=http://127.0.0.1:3001/send
WA_JS_TO=62812xxxxxxx        # digits only, no leading 0, no +
WA_HOST=127.0.0.1
WA_PORT=8080
WA_MAX_PER_MIN=20
WA_ALLOW_IPS=            # optional comma list of allowed client IPs
```

Token: `python3 -c "import secrets;print(secrets.token_hex(32))"`, and a second one
for `WA_JS_TOKEN`.

Providers (pick one `WA_CHANNEL`):

| Provider | Extra keys | Notes |
|---|---|---|
| `whatsapp_js` | `WA_JS_TOKEN`, `WA_JS_URL`, `WA_JS_TO` | local Node sidecar, your own number, QR-paired (section 3.5) |
| `callmebot` | `WA_CALLMEBOT_PHONE`, `WA_CALLMEBOT_KEY` | free, self-messaging only, one number |
| `twilio` | `WA_TWILIO_SID`, `WA_TWILIO_TOKEN`, `WA_TWILIO_FROM`, `WA_TO` | sandbox for testing, real API for production |
| `meta` | `WA_META_TOKEN`, `WA_META_PHONE_ID`, `WA_TO` | official Cloud API; text outside the 24 h window needs an approved **template** |
| `webhook` | `WA_WEBHOOK_URL`, `WA_WEBHOOK_TOKEN` | chain to n8n / Make / another relay |

### 3.3 systemd unit

`/etc/systemd/system/patternbot-wa.service`:

```ini
[Unit]
Description=PatternBot WhatsApp gateway
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=patternbot
Group=patternbot
WorkingDirectory=/opt/patternbot
EnvironmentFile=/etc/patternbot/wa.env
ExecStart=/usr/bin/python3 -m gateway.wa_service
# gateway.wa_service reads WA_* from the environment
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectControlGroups=true

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now patternbot-wa
curl -s http://127.0.0.1:8080/health
journalctl -u patternbot-wa -f
```

### 3.4 Expose it - TLS is not optional

The bind address defaults to `127.0.0.1`, so nothing is reachable until you add a
front door. Pick one:

**Caddy (recommended, ~2 minutes, automatic Let's Encrypt):**

```
wa.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

```bash
sudo apt install caddy          # or the official repo install
sudo systemctl reload caddy
```

**Tailscale (no public exposure at all):**

```bash
curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up
```

Then run with `WA_HOST=100.x.y.z` (the tailnet IP) and use
`http://100.x.y.z:8080/notify` from the PC. The PC must join the same tailnet.

**Firewall**, if you really must use plain HTTP: `sudo ufw allow from <PC public IP> to any port 8080 proto tcp`
plus `WA_ALLOW_IPS=<PC public IP>`. Do this only for a short test.

### 3.5 The JS sidecar (`WA_CHANNEL=whatsapp_js`)

This is the library route: a small Node service that keeps a WhatsApp Web session
alive and exposes one loopback-only endpoint, `POST /send`.

**Library:** [`@whiskeysockets/baileys`](https://github.com/WhiskeySockets/Baileys)
(pinned `7.2.0`) speaks the WhatsApp Web websocket protocol directly, so there is
**no Chromium and no Puppeteer** — about 80–120 MB RSS instead of ~500 MB, which is
what a 2 GB CPU VPS can afford. `whatsapp-web.js` also works: it needs the same
`POST /send {"to","text"}` contract, so you would replace `server.js` and keep
everything else.

```bash
# on the VPS, Node 20+ (Debian/Ubuntu)
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt-get install -y nodejs
node --version          # must be >= 20

sudo mkdir -p /opt/patternbot/whatsapp_js
sudo cp -r <project>/brain/gateway/whatsapp_js/. /opt/patternbot/whatsapp_js/
cd /opt/patternbot/whatsapp_js
sudo npm install --omit=dev --no-audit --no-fund
```

Environment `/etc/patternbot/wa-js.env` (mode `0600`, owner `patternbot`):

```ini
WA_JS_TOKEN=<same value as WA_JS_TOKEN in wa.env>
WA_JS_TO=62812xxxxxxx      # default recipient, digits only
WA_JS_HOST=127.0.0.1       # keep loopback; the Python gateway is the only client
WA_JS_PORT=3001
WA_JS_AUTH_DIR=/var/lib/patternbot/wa-js
```

`/etc/systemd/system/patternbot-wa-js.service`:

```ini
[Unit]
Description=PatternBot WhatsApp sidecar (Baileys)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=patternbot
Group=patternbot
WorkingDirectory=/opt/patternbot/whatsapp_js
EnvironmentFile=/etc/patternbot/wa-js.env
ExecStart=/usr/bin/node server.js
Restart=always
RestartSec=5
StateDirectory=patternbot/wa-js
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true

[Install]
WantedBy=multi-user.target
```

**Pair once:**

```bash
sudo systemctl enable --now patternbot-wa-js
journalctl -u patternbot-wa-js -f        # a QR appears
```

Scan it with **WhatsApp → Linked devices → Link a device**. The log then prints
`connected as 628...@s.whatsapp.net`; the session is stored in `WA_JS_AUTH_DIR` and
survives restarts, so the QR is a one-time step. If the journal mangles the block
characters, `curl -H "Authorization: Bearer $WA_JS_TOKEN"
http://127.0.0.1:3001/qr` returns the raw code string, which any QR generator can
render.

Then point the Python gateway at it and restart:

```bash
sudo sed -i 's/^WA_CHANNEL=.*/WA_CHANNEL=whatsapp_js/' /etc/patternbot/wa.env
sudo systemctl restart patternbot-wa
curl -s http://127.0.0.1:8080/health
```

**Sidecar API** (all require `Authorization: Bearer $WA_JS_TOKEN`, except `/health`):

| Route | Behaviour |
|---|---|
| `GET /health` | `{ok, connected, pairing, user, sent, failed, last_error}` — auth-free for probes |
| `POST /send` | `{"to"?, "text"}` → `200` sent, `503` not paired/reconnecting, `504` send timeout, `400` no recipient/bad body |
| `GET /qr` | current pairing code as JSON (empty string once paired) |
| `POST /logout` | unlinks the device; then delete `WA_JS_AUTH_DIR` and restart to re-pair |

**Failure behaviour is deliberate:** an unpaired or reconnecting sidecar answers
`503`, the Python gateway converts that to `502`, and the PC watcher therefore
**does not** mark the ticket as sent — the alert is retried on the next poll instead
of being lost. There is no queue to leak stale orders.

**Operational notes**

- One linked device per session. Pairing from the same number on a second VPS
  invalidates the first session (normal WhatsApp behaviour).
- `markOnlineOnConnect` is off, so the phone keeps receiving its own notifications.
- Unofficial libraries use the WhatsApp Web multi-device protocol. Your number is
  linked as a device and WhatsApp's terms apply; a ban is unlikely for low-volume
  self-messaging but is not impossible. If that risk is unacceptable, use `meta`
  (official Cloud API) instead — the rest of the chain is unchanged.
- `WA_JS_AUTH_DIR` contains your session credentials: it is gitignored and must be
  `0600`, never copied off the VPS.


---

## 4. Start the PC watcher

```powershell
# secrets stay in the environment of this one process
$env:WA_WEBHOOK_URL   = "https://wa.example.com/notify"
$env:WA_WEBHOOK_TOKEN = "<same token>"

# see what it would send, then send a fake order end-to-end
.\venv\Scripts\python.exe -m brain.notify.open_orders --selftest --send-test --channel webhook

# prime = ignore positions that are already open, then watch
.\venv\Scripts\python.exe -m brain.notify.open_orders --loop --interval 5 `
    --channel webhook --prime --account 94029677
```

Useful flags:

| Flag | Meaning |
|---|---|
| `--once` | one check then exit (default) |
| `--loop --interval N` | poll forever, default 5 s |
| `--prime` | mark currently-open positions as already sent |
| `--no-reason` | skip the CSV lookup entirely |
| `--magic 123456,123457,123458` | restrict to core / scalp / hedge |
| `--account <login>` | refuse to run on any other account |
| `--state <file>` | dedupe store (`brain/notify/state.json`) |
| `--digits 2` | XAUUSD price decimals |
| `--heartbeat` | send liveness heartbeats to VPS `/heartbeat` (enables dead-bot watchdog) |
| `--heartbeat-interval N` | heartbeat period, default 60 s |

Run it from `.\venv` (it needs `MetaTrader5`); `.venv-lora` cannot run it.

Behaviour: a ticket is written to the state file **only after** a successful send,
so a VPS outage means retry on the next poll, not a lost alert. Restarting the
watcher does not resend (state survives), and the gateway deduplicates again by
message hash.

### 4.1 Auto-start on Windows (startup / crash recovery)

The watcher must run on the same PC as MT5. To start it automatically after reboot/logon:

1. Copy `brain/notify/watcher.env.example.ps1` to `brain/notify/watcher.env.ps1` and fill it in
   (local only; gitignored). Set `WA_WEBHOOK_URL`/`WA_WEBHOOK_TOKEN` so the VPS watchdog is active.
2. Test manually: `powershell -ExecutionPolicy Bypass -File .\brain\notify\start_watcher.ps1`
3. Register a Scheduled Task (recommended, runs at logon and restarts on failure):
   `powershell -ExecutionPolicy Bypass -File .\brain\notify\register_startup_task.ps1`

`start_watcher.cmd` is a CMD wrapper (useful for Task Scheduler / Startup folder). The PowerShell
starter loops and restarts the watcher if it exits.

### 4.2 Dead-bot watchdog (VPS heartbeat)

The PC cannot usually be pinged inbound (NAT), so liveness is **PC -> VPS**: the watcher POSTs
`/heartbeat` to the gateway every `--heartbeat-interval` seconds (and once on init with
`status=init`). The gateway tracks the last heartbeat per node (account id).

- If no heartbeat arrives within `WA_HEARTBEAT_TIMEOUT` (default 120s), the gateway sends one
  **"BOT DEAD / NO HEARTBEAT"** message and **stops alerting** (no repeated spam) until a heartbeat
  is received again.
- When the PC/watcher comes back and sends a heartbeat, the gateway re-arms. Recovery/init
  notifications are controlled by `WA_HEARTBEAT_NOTIFY_RECOVERY` (default on) and
  `WA_HEARTBEAT_NOTIFY_INIT` (default off, because `--notify-start` already sends a config message).

Gateway env (see `docker/wa.env.example`): `WA_HEARTBEAT_TIMEOUT`, `WA_HEARTBEAT_NOTIFY_RECOVERY`,
`WA_HEARTBEAT_NOTIFY_INIT`. Watcher flags: `--heartbeat`, `--heartbeat-url`, `--heartbeat-token`,
`--heartbeat-interval`.

---

## 5. Operating notes

| Concern | Behaviour |
|---|---|
| VPS down | watcher logs the error and retries every interval; nothing is marked sent |
| Token wrong | gateway answers `401`, watcher logs `send failed: webhook: HTTP 401` |
| Duplicate POST | gateway answers `200 {"duplicate": true}` and does not re-send |
| Loop bug / spam | `WA_MAX_PER_MIN` (default 20) then `429` |
| Wrong account | `--account` refuses to start |
| Body size | 8 KB cap; text truncated to 3500 chars |
| WhatsApp not paired | sidecar `503` → gateway `502` → watcher retries; nothing marked sent |
| Phone offline / logged out | sidecar sets `pairing: true`, `/health` says so; re-scan the QR |
| PC/watcher dead | no heartbeat within `WA_HEARTBEAT_TIMEOUT` -> gateway sends one dead alert, then stays quiet until a heartbeat returns |
| Trading authority | **none** - this is a one-way notification sink, it can never place or close an order |

This is infrastructure for alerts only. It is not part of the validated strategy
path and must not be used to feed decisions back into the EA (that is Phase E's
`/decision`, still `501` and unpromoted).
