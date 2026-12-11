# CI/CD: automatic deployment of the notification stack

Two workflows in `.github/workflows/`:

| Workflow | File | Trigger | Does |
|---|---|---|---|
| `ci` | `ci.yml` | every push + PR | compiles the Python tree, imports the gateway, runs the watcher self-test, `npm ci` + `node --check`, builds **both** Docker images (no push), validates all three compose files, and lints the workflows themselves |
| `deploy` | `deploy.yml` | push to `master` touching `brain/gateway/**`, tags `v*`, or manual dispatch | builds and pushes both images to GHCR, then pulls + recreates the stack on the VPS over SSH |

```
push/PR ──► ci ──► python · node · docker (no push) · compose validate
                        │
push master / tag v* ───┴──► deploy.build ──► ghcr.io/<owner>/patternbot-wa-gateway:<tag>
                                            ghcr.io/<owner>/patternbot-wa-js:<tag>
                                                    │
                                                    ▼
                                    deploy.deploy ──SSH──► VPS: docker compose pull && up -d
```

Only the **notification stack** is deployed. `PatternBot.mq5`, the `.set` presets, the frozen
model and the PC-side watcher are deliberately excluded:

- the EA needs MetaEditor + a running MT5 terminal, neither of which exists on a GitHub-hosted
  runner, and it lives outside this repository anyway;
- `brain/notify/open_orders.py` needs the `MetaTrader5` package and a live terminal, so it stays
  on the trading PC.

---

## 1. Image naming and tags

Images are published to GHCR under the repository owner:

```
ghcr.io/<owner>/patternbot-wa-gateway
ghcr.io/<owner>/patternbot-wa-js
```

Tags produced per event:

| Trigger | Tags |
|---|---|
| push to `master` (gateway paths) | `sha-<12>`, `edge` |
| tag `vX.Y.Z` | `vX.Y.Z`, `latest`, `sha-<12>` |
| `workflow_dispatch` | `sha-<12>`, `manual` |

The deploy always uses the exact `sha-…` / `vX.Y.Z` tag, never a floating one, so a redeploy
cannot silently change what is running.

The images carry `org.opencontainers.image.source`, which links each package back to this repo
in the GitHub UI.

---

## 2. One-time VPS preparation

The deploy job copies only two files (`docker-compose.ghcr.yml`, `deploy_remote.sh`). Secrets and
the WhatsApp session are **never** copied, so create them once:

```bash
sudo mkdir -p /opt/patternbot/gateway/docker
sudo chown -R "$USER" /opt/patternbot

cd /opt/patternbot/gateway/docker
cp /dev/null wa.env && chmod 600 wa.env          # fill from wa.env.example
cp /dev/null wa-js.env && chmod 600 wa-js.env   # fill from wa-js.env.example
```

Use the two example files from `brain/gateway/docker/` as the template
(`wa.env.example`, `wa-js.env.example`). `WA_JS_TOKEN` must be identical in both files and
`WA_JS_TO` must be digits only.

Then pair once (this is the only step that cannot be automated):

```bash
cd /opt/patternbot/gateway/docker
WA_TAG=edge docker compose -f docker-compose.ghcr.yml up -d
docker compose -f docker-compose.ghcr.yml logs -f wa-js      # scan the QR
```

The session lives in the `patternbot-wa_wa_js_session` volume. `docker-compose.ghcr.yml` keeps
the same project name and volume name as `docker-compose.yml`, so switching between the two never
un-pairs the phone.

---

## 3. Repository secrets

Settings → Secrets and variables → Actions → **New repository secret**.

| Secret | Required | Purpose |
|---|---|---|
| `DEPLOY_HOST` | yes | VPS hostname or IP |
| `DEPLOY_USER` | yes | SSH user that can run `docker` (usually in the `docker` group) |
| `DEPLOY_SSH_KEY` | yes | private key (PEM/OpenSSH) whose public half is in `~/.ssh/authorized_keys` on the VPS |
| `DEPLOY_PORT` | no | SSH port, default `22` |
| `DEPLOY_PATH` | no | remote compose dir, default `/opt/patternbot/gateway/docker` |
| `GHCR_PULL_USER` | no | only if the GHCR packages stay private |
| `GHCR_PULL_TOKEN` | no | PAT with `read:packages`, only if the packages stay private |

Generate a dedicated key (do **not** reuse your personal key):

```bash
ssh-keygen -t ed25519 -C "github-actions-patternbot" -f ./deploy_key -N ""
# public half -> VPS
ssh-copy-id -i ./deploy_key.pub user@vps
# private half -> DEPLOY_SSH_KEY secret
```

Lock the key down on the VPS (append to `~/.ssh/authorized_keys`):

```
no-agent-forwarding,no-port-forwarding,no-pty,no-user-rc,no-X11-forwarding ssh-ed25519 AAAA...
```

`no-pty` keeps the key from being usable as an interactive shell while still allowing `ssh host
"command"`.

### Making the packages public (no PAT needed)

Package → **Package settings** → *Change visibility* → Public. Then leave `GHCR_PULL_TOKEN`
unset: the deploy pulls anonymously. The package contains only code that is already in this
repository, so there is nothing to leak.

If you keep them private, create a classic PAT with `read:packages` and store it as
`GHCR_PULL_TOKEN`; `GHCR_PULL_USER` defaults to the repository owner.

### Optional approval gate

The deploy job uses `environment: production`. Create that environment
(Settings → Environments → `production`) and add *Required reviewers* if you want a human click
before every deploy. Without protection rules the workflow runs immediately.

---

## 4. First deploy

1. Push to `master` (any change under `brain/gateway/**`) or run **Actions → deploy → Run
   workflow**.
2. Watch `build` publish four tags, then `deploy`:
   - `mkdir -p` the remote directory,
   - `scp` the compose file + deploy script,
   - optional `docker login ghcr.io` on the VPS,
   - `WA_TAG=<sha> bash ./deploy_remote.sh`.
3. The job fails if the gateway container never reports `healthy`; it then prints the last 60
   lines of both logs and leaves the previous container's id in the output.

Verify from the VPS:

```bash
cd /opt/patternbot/gateway/docker
cat .deployed_tag                                  # tag that CI just installed
docker compose -f docker-compose.ghcr.yml ps
curl -s http://127.0.0.1:8080/health
```

Then a real message (the same call the trading PC makes):

```bash
curl -s -X POST http://127.0.0.1:8080/notify \
  -H "Authorization: Bearer $WA_GATEWAY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text":"CI/CD deploy smoke test"}'
```

---

## 5. Rollback

Every deploy records the tag it installed in `.deployed_tag`, and the previous image tag stays in
the local Docker store (only dangling images are pruned).

```bash
cd /opt/patternbot/gateway/docker
WA_TAG=sha-0f31c9a2b7e4 bash ./deploy_remote.sh
```

Or re-run the workflow on an older commit (`workflow_dispatch` on that branch) — not
recommended, since `workflow_dispatch` rebuilds from the selected ref.

---

## 6. Manual deploy (no CI)

```bash
cd /opt/patternbot/gateway/docker
WA_TAG=v1.0.0 WA_REGISTRY=ghcr.io/<owner> bash ./deploy_remote.sh
```

Useful when you want to pin a tag without going through Actions, or when debugging the host.

---

## 7. What CI protects against

- a Python syntax error in `brain/`, `comparison/`, `research/` or the top-level modules;
- a gateway module that no longer imports (stdlib-only, so it runs on Linux);
- a broken notification message format (`open_orders --selftest`);
- a broken `package-lock.json` or JS syntax error in the sidecar;
- a Dockerfile that no longer builds (both images are built on every PR);
- a compose file that no longer parses, including the TLS overlay and the GHCR overlay;
- CRLF line endings in `.sh`/`.yml` (bash would fail on the VPS);
- duplicated YAML keys and other workflow mistakes (`dev/check_workflows.py`, plus `actionlint`
  locally — see below).

Run the same checks locally:

```powershell
.\\venv\\Scripts\\python.exe -m compileall -q brain comparison research main.py Indicators.py Logger.py
.\\venv\\Scripts\\python.exe -m brain.notify.open_orders --selftest
.\\venv\\Scripts\\python.exe dev\\check_workflows.py
```

`actionlint` is not installed by this repo; download the Windows binary from
<https://github.com/rhysd/actionlint/releases> and run `actionlint` in the repo root for the full
GitHub Actions schema check.

---

## 8. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `DEPLOY_SSH_KEY is not set` | Add the three required secrets (section 3) |
| `Permission denied (publickey)` | Public key not in `~/.ssh/authorized_keys`, or `DEPLOY_USER` wrong |
| `Host key verification failed` | The VPS host key changed. Remove the stale entry from the runner's `known_hosts` (it is ephemeral, so this usually means the keyscan in the job hit a different host) |
| `FATAL: wa.env is missing` | The deploy refuses to invent secrets: create `wa.env` / `wa-js.env` on the VPS once |
| `pull access denied` | GHCR packages are private and `GHCR_PULL_TOKEN` is unset, or the PAT lacks `read:packages` |
| `FATAL: gateway did not become healthy` | `docker compose ... logs gateway` — usually a bad token or a misconfigured `WA_JS_URL` |
| Gateway `502 whatsapp-js: HTTP 503` | Session unpaired: `docker compose logs -f wa-js` and scan the QR |
| Deploy ran but nothing changed | The tag filter skipped it: only `brain/gateway/**` (and the workflow file) trigger on `master`; use **Run workflow** for anything else |
| WhatsApp says the device was removed | The volume was recreated (e.g. `down -v`). Re-pair and keep the volume |

---

## 9. Security notes

- The SSH key is stored as a repository secret and written to a throwaway runner only.
- Secrets are never copied to the VPS; only `docker-compose.ghcr.yml` and `deploy_remote.sh` are.
- `wa.env` / `wa-js.env` stay on the VPS with `chmod 600` and are git-ignored.
- The gateway still binds `127.0.0.1:8080`; CI does not change any exposure.
- The deploy job pins the image by immutable tag, so "what is running" is always traceable to a
  commit.
- The pipeline has **no trading authority**: nothing in it can reach the EA, the presets or the
  account.
