#!/usr/bin/env bash
#
# Runs ON THE VPS. Pulls the images published by GitHub Actions and recreates
# the two notification containers in place.
#
# Called by .github/workflows/deploy.yml:
#   cd <deploy dir> && WA_TAG=<tag> WA_REGISTRY=<ghcr.io/owner> bash ./deploy_remote.sh
#
# Safe to run by hand:
#   cd /opt/patternbot/gateway/docker && WA_TAG=latest bash ./deploy_remote.sh
#
# What it will NOT do:
#   * touch wa.env / wa-js.env  (they are server-side secrets)
#   * remove the wa_js_session volume (that is the paired WhatsApp session)
#   * expose anything on 0.0.0.0
#
set -euo pipefail

cd "$(dirname "$0")"

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.ghcr.yml}"
WA_TAG="${WA_TAG:-latest}"
export WA_TAG
if [ -n "${WA_REGISTRY:-}" ]; then
  export WA_REGISTRY
fi

echo "== PatternBot notification stack deploy =="
echo "   dir     : $(pwd)"
echo "   compose : $COMPOSE_FILE"
echo "   tag     : $WA_TAG"
echo "   registry: ${WA_REGISTRY:-(compose default)}"

# --- preflight -------------------------------------------------------------- #
if ! command -v docker >/dev/null 2>&1; then
  echo "FATAL: docker is not installed on this host" >&2
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "FATAL: 'docker compose' (v2 plugin) is required" >&2
  exit 1
fi
if [ ! -f "$COMPOSE_FILE" ]; then
  echo "FATAL: $COMPOSE_FILE not found in $(pwd)" >&2
  exit 1
fi
for f in wa.env wa-js.env; do
  if [ ! -f "$f" ]; then
    echo "FATAL: $f is missing in $(pwd)." >&2
    echo "       Create it once from the example:" >&2
    echo "         cp ${f}.example $f && chmod 600 $f   # then fill in the tokens" >&2
    echo "       CI never writes these files on purpose." >&2
    exit 1
  fi
done

# --- pull + recreate -------------------------------------------------------- #
docker compose -f "$COMPOSE_FILE" pull

BEFORE="$(docker compose -f "$COMPOSE_FILE" ps -q gateway 2>/dev/null || true)"
docker compose -f "$COMPOSE_FILE" up -d --remove-orphans

# --- health gate ------------------------------------------------------------ #
ok=0
for _ in $(seq 1 45); do
  cid="$(docker compose -f "$COMPOSE_FILE" ps -q gateway 2>/dev/null || true)"
  if [ -z "$cid" ]; then
    st="missing"
  else
    st="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$cid" 2>/dev/null || echo unknown)"
  fi
  case "$st" in
    healthy)   ok=1; break ;;
    unhealthy) echo "gateway reported unhealthy" >&2; break ;;
  esac
  sleep 2
done

echo
docker compose -f "$COMPOSE_FILE" ps

if [ "$ok" -ne 1 ]; then
  echo
  echo "FATAL: gateway did not become healthy (last state: ${st:-unknown})" >&2
  echo "--- gateway logs ---" >&2
  docker compose -f "$COMPOSE_FILE" logs --tail 60 gateway >&2 || true
  echo "--- wa-js logs ---" >&2
  docker compose -f "$COMPOSE_FILE" logs --tail 60 wa-js >&2 || true
  if [ -n "$BEFORE" ]; then
    echo
    echo "Previous gateway container id: $BEFORE (still present, got replaced)" >&2
  fi
  exit 1
fi

# --- local liveness probe --------------------------------------------------- #
if command -v curl >/dev/null 2>&1; then
  echo -n "health: "
  curl -fsS --max-time 5 http://127.0.0.1:8080/health || echo "(curl failed; container is healthy though)"
  echo
fi

# Remember what is running so a rollback is a one-liner (see CI-CD.md).
echo "$WA_TAG" > .deployed_tag
echo "== deployed tag $WA_TAG"

# Reclaim space from the image we just replaced. Dangling only - the previous
# tag stays in the local store for a fast rollback.
docker image prune -f >/dev/null || true
