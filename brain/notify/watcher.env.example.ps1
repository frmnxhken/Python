# Copy to watcher.env.ps1 (same folder) and fill in. DO NOT commit watcher.env.ps1.
# This file is dot-sourced by start_watcher.ps1.

# --- delivery (choose one) ---
# A) VPS gateway (recommended - enables VPS dead-bot watchdog):
$env:WATCHER_CHANNEL = "webhook"
$env:WA_WEBHOOK_URL = "https://YOUR-VPS/notify"   # or http://100.x.y.z:8080/notify (Tailscale)
$env:WA_WEBHOOK_TOKEN = "REPLACE_WITH_WA_GATEWAY_TOKEN"

# B) Direct Telegram (no VPS watchdog):
# $env:WATCHER_CHANNEL = "telegram"
# $env:TG_BOT_TOKEN = "REPLACE"
# $env:TG_CHAT_ID = "REPLACE"

# --- watcher ---
$env:WATCHER_MODE = "SNIPE"          # label only; watcher cannot read EA StrategyMode
$env:WATCHER_INTERVAL = "5"
$env:WATCHER_HEARTBEAT_INTERVAL = "60"  # used when a gateway URL is known

# Optional: refuse to run on the wrong MT5 account
# $env:MT5_LOGIN = "99035572"

# Optional: explicit heartbeat endpoint/token (normally derived from WA_WEBHOOK_URL)
# $env:WA_HEARTBEAT_URL = "https://YOUR-VPS/heartbeat"
# $env:WA_HEARTBEAT_TOKEN = "REPLACE_WITH_WA_GATEWAY_TOKEN"
