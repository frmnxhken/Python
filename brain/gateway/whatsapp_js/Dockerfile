# syntax=docker/dockerfile:1
#
# WhatsApp sidecar (Node + Baileys) - see ./README.md and ../README.md section 3.5.
#
# Baileys talks the WhatsApp Web websocket protocol directly, so there is no
# Chromium/Puppeteer here: the runtime image needs no browser, no --shm-size and
# no extra OS packages. Everything in the dependency tree is pure JavaScript.
#
#   docker build -t patternbot/wa-js:1.0 .
#   docker run -d --name wa-js -p 127.0.0.1:3001:3001 \
#     -e WA_JS_TOKEN=... -e WA_JS_TO=62812xxxxxxx \
#     -v wa_js_session:/data patternbot/wa-js:1.0

# ---- dependencies --------------------------------------------------------- #
FROM node:22-bookworm-slim AS deps
WORKDIR /build
COPY package.json package-lock.json ./
# `npm ci` needs the lockfile and installs only what production needs.
RUN npm ci --omit=dev --no-audit --no-fund \
    && npm cache clean --force

# ---- runtime -------------------------------------------------------------- #
FROM node:22-bookworm-slim
ENV NODE_ENV=production \
    WA_JS_HOST=0.0.0.0 \
    WA_JS_PORT=3001 \
    WA_JS_AUTH_DIR=/data

WORKDIR /app
COPY --from=deps /build/node_modules ./node_modules
COPY package.json server.js ./

# The session directory must be writable by the unprivileged user that runs the
# process. A named volume inherits this ownership on first use.
RUN mkdir -p /data && chown -R node:node /data /app
USER node

EXPOSE 3001
VOLUME ["/data"]

# Liveness only: /health answers 200 even while unpaired (pairing=true), which is
# what we want - an unpaired sidecar is running, not broken.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD node -e "fetch('http://127.0.0.1:'+(process.env.WA_JS_PORT||3001)+'/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"

CMD ["node", "server.js"]
