# Docker deployment (VPS)

Runs the two notification services on the VPS, isolated from everything else:

```
[Windows PC]                                        [VPS: docker compose]                [Phone]
MT5 + PatternBot                                     gateway  (127.0.0.1:8080)
 brain/notify/open_orders.py --POST /notify-------->   token / dedupe / rate limit
                                                        |
                                                        +--POST /send--> wa-js (:3001, not published)
                                                                             QR-paired session
                                                                             volume wa_js_session
```

Two containers, because they have different runtimes and different blast radius:

| Service | Image | State | Reachable from |
|---|---|---|---|
| `gateway` | `python:3.12-slim`, stdlib only | none | host loopback `127.0.0.1:8080` |
| `wa-js` | `node:22-bookworm-slim` + Baileys 7.2.0 | `/data` volume (session) | the `wa` network only |

The PC watcher is **not** containerised: it needs `MetaTrader5` and a running
terminal, so it stays on the trading PC.

---

## 1. What to copy to the VPS

Only this subtree (it is self-contained):

```
brain/gateway/
├── Dockerfile              # gateway image
├── .dockerignore
├── channels.py  messages.py  wa_service.py  __init__.py
├── docker/                 # <- compose + env files (this directory)
│   ├── docker-compose.yml
│   ├── docker-compose.tls.yml
│   ├── Caddyfile
│   └── *.env.example
└── whatsapp_js/
    ├── Dockerfile
    ├── .dockerignore
    ├── package.json  package-lock.json  server.js
```

```bash
# from the project root on the PC
scp -r brain/gateway user@vps:/tmp/wa-gateway
ssh user@vps 'sudo mkdir -p /opt/patternbot && sudo cp -r /tmp/wa-gateway /opt/patternbot/gateway && sudo chown -R $USER /opt/patternbot'
```

## 2. Configure

```bash
cd /opt/patternbot/gateway/docker
cp wa.env.example wa.env
cp wa-js.env.example wa-js.env

# two independent secrets
python3 -c "import secrets;print(secrets.token_hex(32))"    # -> WA_GATEWAY_TOKEN
python3 -c "import secrets;print(secrets.token_urlsafe(32))" # -> WA_JS_TOKEN (both files)
chmod 600 wa.env wa-js.env
```

- `WA_JS_TO` must be **digits only** in international format: `+62 812 3456 7890`
  becomes `6281234567890`. A leading `0` is rejected by the sidecar on purpose.
- `WA_JS_TOKEN` must be **identical** in `wa.env` and `wa-js.env`.
- `WA_JS_URL` is supplied by compose as `http://wa-js:3001/send`; don't set it.

## 3. Build and start

```bash
docker compose build
docker compose up -d
docker compose ps
```

Expected: both `running`, `wa-js` reports `healthy`.

## 4. Pair the WhatsApp session (once)

```bash
docker compose logs -f wa-js
```

A QR appears (the logs are plain text, so it scans normally). Open **WhatsApp →
Linked devices → Link a device** and scan it. Success prints:

```
connected as 628...@s.whatsapp.net
```

The session is stored in the `wa_js_session` volume and survives restarts,
rebuilds and server reboots. Waiting longer than the QR lifetime is fine: a new
one is printed automatically until pairing succeeds. If your SSH client mangles
the block characters, fetch the raw code:

```bash
docker compose exec wa-js node -e "fetch('http://127.0.0.1:3001/qr',{headers:{Authorization:'Bearer '+process.env.WA_JS_TOKEN}}).then(r=>r.json()).then(j=>console.log(j.qr))"
```

## 5. Verify end to end

```bash
# gateway liveness + which provider is armed
curl -s http://127.0.0.1:8080/health

# token check (should be 401)
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8080/notify -d '{}'

# real delivery: replace <token> with WA_GATEWAY_TOKEN
curl -s -X POST http://127.0.0.1:8080/notify \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"text":"PatternBot gateway test"}'
```

`{"ok": true, "sent": true, "provider": "whatsapp_js"}` means the whole chain
works and you should have a WhatsApp message on your phone.

Then start the watcher on the trading PC (see `../README.md` section 4):

```powershell
.\venv\Scripts\python.exe -m brain.notify.open_orders --loop --interval 5 `
    --channel webhook --webhook-url https://wa.example.com/notify --prime
```

## 6. Exposing it to the trading PC

The gateway is published on host loopback only, so the PC needs a front door.
Pick **one**:

**a) Caddy in Docker (automatic HTTPS).** DNS `A` record → VPS, ports 80/443 free:

```bash
cd /opt/patternbot/gateway/docker
cp docker.env.example .env          # set WA_DOMAIN=wa.example.com
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d
curl -s https://wa.example.com/health
```

The Caddy container reaches the gateway as `gateway:8080` over the internal
network; the `127.0.0.1:8080` publish stays for local debugging.

**b) Tailscale (no public exposure).** On the VPS:

```bash
curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up
```

Keep the gateway on `127.0.0.1:8080` and forward the tailnet address to it, e.g.
`sudo tailscale serve --bg 8080` (or a tiny `socat`/`nginx` on the tailnet IP).
The PC joins the same tailnet and posts to `http://100.x.y.z:8080/notify`.

**c) An existing web server on the VPS.** Keep the published loopback port and
proxy `https://wa.example.com/notify` → `http://127.0.0.1:8080`, with TLS.

Do **not** change `ports: 127.0.0.1:8080:8080` to `0.0.0.0` — that would expose
the gateway directly to the internet; the bearer token is the only defence.

## 7. Gateway on the host instead of in Docker

You can containerise only the sidecar and keep the Python gateway under systemd
(that is the setup in `../README.md` section 3.3). Add a `ports` entry:

```yaml
  wa-js:
    ports:
      - "127.0.0.1:3001:3001"    # loopback only
```

then in the gateway's env: `WA_JS_URL=http://127.0.0.1:3001/send`. Never publish
`3001` on `0.0.0.0` - there is no token-less mode outside local dev.

## 8. Operations

> **Automated path:** pushes to `master` that touch `brain/gateway/**` (and `v*` tags) build both
> images in GitHub Actions, publish them to GHCR and redeploy this directory over SSH. See
> **`CI-CD.md`** for the one-time setup, the secret list and rollback. The commands below are the
> manual equivalent.

```bash
docker compose ps
docker compose logs -f --tail 50 gateway wa-js
docker compose restart gateway
docker compose down            # keeps volumes
docker compose up -d --build   # after copying new code
docker compose down -v         # DESTROYS the session: you must re-scan the QR
```

Back up the session (so a lost server does not mean re-pairing):

```bash
docker run --rm -v patternbot-wa_wa_js_session:/data -v "$PWD":/backup alpine \
  tar czf /backup/wa-session.tgz -C /data .
```

Restore it into a fresh volume before starting `wa-js`.

Upgrade the sidecar after pulling new code: `docker compose build wa-js &&
docker compose up -d wa-js`. The session volume is untouched.

## 9. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `wa-js` is `unhealthy` | It answers `/health` 200 even when unpaired, so unhealthy means the process died: `docker compose logs wa-js` |
| gateway returns `502` with `whatsapp-js: HTTP 503` | Session not paired or reconnecting. `docker compose logs wa-js` for the QR; check `curl -s localhost:8080/health` |
| QR never appears | Outbound `wss://web.whatsapp.com` blocked. Test: `docker compose exec wa-js node -e "fetch('https://web.whatsapp.com').then(r=>console.log(r.status)).catch(e=>console.log('blocked',e.message))"` |
| `{"ok": true, "duplicate": true}` on the test POST | Same message text was already delivered within 24 h; change the text |
| `429` | `WA_MAX_PER_MIN` reached - a loop is posting too fast |
| `401` | `WA_GATEWAY_TOKEN` on the PC differs from `wa.env` |
| WhatsApp shows the device offline after a reboot | `restart: unless-stopped` handles it; if the phone removed the device, delete the volume and re-pair |
| Logged out (`logged out (401)`) | Re-link: `docker compose down`, `docker volume rm patternbot-wa_wa_js_session`, `up -d`, scan again |
| Permission denied on `/data` | You replaced the named volume with a bind mount; run as uid 1000 (`chown -R 1000:1000 <dir>`) or use the named volume |

## 10. Notes and limits

- **No queue.** If the session is down, the gateway answers `502` and the PC
  watcher keeps the ticket unsent, retrying every poll. A stale order can never
  be delivered late - that is deliberate.
- **One linked device per session.** Pairing the same number elsewhere
  invalidates this one (normal WhatsApp behaviour).
- **Unofficial protocol.** Baileys links your number as a device under WhatsApp's
  terms. Low-volume self-alerts are routine, but a ban is not impossible; if that
  risk is unacceptable, set `WA_CHANNEL=meta` (official Cloud API) in `wa.env`,
  remove the `wa-js` service, and keep everything else.
- **No trading authority.** This stack can only deliver text. It has no endpoint
  that reaches the EA, and `/decision` (Phase E) still answers `501`.
- Images are built locally (`patternbot/wa-js:1.0`, `patternbot/wa-gateway:1.0`);
  nothing is pulled from a third-party registry.
