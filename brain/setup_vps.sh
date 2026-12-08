#!/usr/bin/env bash
# Bootstrap the 2 GB Linux CPU VPS for the prompt-based news scorer.
# Review before running. Run as root (or with sudo). Idempotent.
set -euo pipefail

MODEL="${OLLAMA_MODEL:-qwen2.5:1.5b}"   # instruct, Q4_K_M default, ~986 MB
SWAP_SIZE="${SWAP_SIZE:-4G}"
# Latest stable as of 2026-11-20 is v0.40.16. Leave blank to take whatever the
# official installer currently serves; pin with: OLLAMA_VERSION=0.40.16
OLLAMA_VERSION="${OLLAMA_VERSION:-}"

echo "==> model: $MODEL ; swap: $SWAP_SIZE ; pinned version: ${OLLAMA_VERSION:-latest}"

# --- 0. Disk: the Ollama runtime alone is ~1.5 GB compressed / ~3 GB unpacked,
#       plus ~1 GB for the model. Need ~5 GB free. -----------------------------
FREE_GB=$(df -BG / | awk 'NR==2 {gsub(/G/,"",$4); print $4}')
if [ "$FREE_GB" -lt 6 ]; then
  echo "WARNING: only ${FREE_GB} GB free on / — Ollama needs ~5 GB. Aborting." >&2
  exit 1
fi

# --- 1. Swap: 2 GB RAM will OOM a 1.5B model under load without it. -----------
if ! swapon --show 2>/dev/null | grep -q '/swapfile'; then
  if [ ! -f /swapfile ]; then
    fallocate -l "$SWAP_SIZE" /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
  fi
  swapon /swapfile
fi
grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
swapon --show

# --- 2. Ollama official installer (creates systemd service on 127.0.0.1:11434).
#       Do NOT use the distro package — it is usually many versions behind. ---
if ! command -v ollama >/dev/null 2>&1; then
  if [ -n "$OLLAMA_VERSION" ]; then
    OLLAMA_VERSION="$OLLAMA_VERSION" curl -fsSL https://ollama.com/install.sh | sh
  else
    curl -fsSL https://ollama.com/install.sh | sh
  fi
fi

# --- 3. Constrain memory. On 2 GB, multiple parallel slots or an 8k context
#       each load a KV cache and can OOM the box. Our prompt is ~800 tokens. ---
mkdir -p /etc/systemd/system/ollama.service.d
cat > /etc/systemd/system/ollama.service.d/10-lowmem.conf <<'EOF'
[Service]
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
Environment="OLLAMA_CONTEXT_LENGTH=2048"
EOF
systemctl daemon-reload
systemctl enable --now ollama
systemctl restart ollama

# --- 4. Pull the model and smoke-test. --------------------------------------
ollama --version
ollama pull "$MODEL"
ollama list
ollama run "$MODEL" 'Reply with the single word: OK'

echo "==> DONE. Verify: curl -s http://127.0.0.1:11434/api/tags"
echo "==> Do NOT expose port 11434 publicly (no TLS/VPN yet)."
