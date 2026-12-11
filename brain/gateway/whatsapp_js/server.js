'use strict';
/**
 * WhatsApp sidecar for the PatternBot VPS gateway.
 *
 * The Python gateway (`brain/gateway/wa_service.py`) stays the single token-protected
 * front door; this process only owns the WhatsApp Web session and turns
 *
 *     POST /send  {"to": "62812...", "text": "..."}
 *
 * into one WhatsApp message. It is bound to loopback by default, so it is not
 * reachable from outside the VPS.
 *
 * Library choice: **Baileys** (`@whiskeysockets/baileys`) speaks the WhatsApp Web
 * websocket protocol directly - no Chromium, no Puppeteer, ~100 MB RSS instead of
 * ~500 MB. That matters on the 2 GB CPU VPS. `whatsapp-web.js` would work behind
 * the same `/send` contract if you ever prefer it; only this file changes.
 *
 * Env:
 *   WA_JS_TOKEN      shared secret; the Python gateway sends it as a bearer token.
 *                    Required - the process exits without it (fail closed).
 *   WA_JS_TO         default recipient (E.164 digits, e.g. 62812xxxxxxx).
 *   WA_JS_HOST       bind address, default 127.0.0.1
 *   WA_JS_PORT       default 3001
 *   WA_JS_AUTH_DIR   session store, default ./auth (contains your WhatsApp creds!)
 *   WA_JS_LOG_LEVEL  pino level for library noise, default "silent"
 *   WA_JS_INSECURE_DEV=1  only for a throwaway local test: allow no token
 *
 * Pairing: start it, scan the printed QR with WhatsApp > Linked devices.
 * The session is written to WA_JS_AUTH_DIR and survives restarts.
 */
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const pino = require('pino');
const qrcode = require('qrcode-terminal');
const {
  default: makeWASocket,
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion,
  Browsers,
} = require('@whiskeysockets/baileys');

const HOST = process.env.WA_JS_HOST || '127.0.0.1';
const PORT = Number(process.env.WA_JS_PORT || 3001);
const TOKEN = (process.env.WA_JS_TOKEN || '').trim();
const AUTH_DIR = path.resolve(process.env.WA_JS_AUTH_DIR || path.join(__dirname, 'auth'));
const DEFAULT_TO = (process.env.WA_JS_TO || process.env.WA_TO || '').trim();
const LOG_LEVEL = process.env.WA_JS_LOG_LEVEL || 'silent';
const INSECURE_DEV = process.env.WA_JS_INSECURE_DEV === '1';

const VERSION = '1.0';
const MAX_BODY = 16 * 1024;          // gateway truncates at 3500 chars already
const MAX_TEXT = 8000;
const SEND_TIMEOUT_MS = 20_000;
const RECONNECT_MIN_MS = 2_000;
const RECONNECT_MAX_MS = 30_000;

if (!TOKEN && !INSECURE_DEV) {
  console.error('refusing to start: set WA_JS_TOKEN (or WA_JS_INSECURE_DEV=1 for a throwaway test)');
  process.exit(2);
}

const state = {
  sock: null,
  connected: false,
  pairing: false,        // waiting for a QR scan
  lastQr: '',
  qrAt: 0,
  sent: 0,
  failed: 0,
  started: Date.now(),
  lastError: '',
  user: '',
  retries: 0,
  shuttingDown: false,
};

function log(msg) {
  const stamp = new Date().toISOString().replace(/\.\d+Z$/, 'Z');
  console.log(`${stamp} ${msg}`);
}

// --------------------------------------------------------------------------- //
// recipient handling
// --------------------------------------------------------------------------- //
function toJid(raw) {
  const value = String(raw || '').trim();
  if (!value) return '';
  if (value.includes('@')) return value;                 // user / group / broadcast jid
  const digits = value.replace(/[^0-9]/g, '');
  if (!digits) throw new Error(`not a phone number: ${value}`);
  if (digits.startsWith('0')) {
    throw new Error(`use international format without the leading 0 (got ${value})`);
  }
  if (digits.length < 8) throw new Error(`phone number too short: ${value}`);
  if (digits.length > 15) throw new Error(`phone number too long: ${value}`);
  return `${digits}@s.whatsapp.net`;
}

// --------------------------------------------------------------------------- //
// whatsapp session
// --------------------------------------------------------------------------- //
async function connect() {
  const { state: authState, saveCreds } = await useMultiFileAuthState(AUTH_DIR);
  let version;
  try {
    ({ version } = await fetchLatestBaileysVersion());
  } catch (err) {
    version = undefined;                                 // library falls back
  }

  const sock = makeWASocket({
    version,
    auth: authState,
    logger: pino({ level: LOG_LEVEL }),
    browser: Browsers.ubuntu('PatternBot'),
    markOnlineOnConnect: false,      // don't steal the phone's notification state
    syncFullHistory: false,
    generateHighQualityLinkPreview: false,
  });
  state.sock = sock;

  sock.ev.on('creds.update', saveCreds);

  sock.ev.on('connection.update', (update) => {
    const { connection, lastDisconnect, qr } = update || {};

    if (qr) {
      state.lastQr = qr;
      state.qrAt = Date.now();
      state.pairing = true;
      state.connected = false;
      log('pairing required - scan this QR with WhatsApp > Linked devices:');
      qrcode.generate(qr, { small: true });
    }

    if (connection === 'open') {
      state.connected = true;
      state.pairing = false;
      state.lastQr = '';
      state.retries = 0;
      state.lastError = '';
      state.user = sock.user?.id || '';
      log(`connected as ${state.user || '(unknown)'}`);
    }

    if (connection === 'close') {
      state.connected = false;
      const code = lastDisconnect?.error?.output?.statusCode;
      state.lastError = String(lastDisconnect?.error?.message || code || 'closed');

      if (state.shuttingDown) return;

      if (code === DisconnectReason.loggedOut) {
        // The phone removed this linked device: auto-retrying would only loop.
        state.pairing = true;
        log(`logged out (${code}) - delete ${AUTH_DIR} and restart to pair again`);
        return;
      }

      const delay = Math.min(
        RECONNECT_MAX_MS,
        RECONNECT_MIN_MS * 2 ** Math.min(state.retries, 4),
      );
      state.retries += 1;
      log(`disconnected (${code ?? '?'}: ${state.lastError}) - retrying in ${delay} ms`);
      setTimeout(() => {
        connect().catch((err) => log(`reconnect failed: ${err.message}`));
      }, delay);
    }
  });

  return sock;
}

async function sendText(to, text) {
  if (!state.connected || !state.sock) {
    const err = new Error('whatsapp session not connected (pair or wait for reconnect)');
    err.code = 'NOT_CONNECTED';
    throw err;
  }
  const jid = toJid(to || DEFAULT_TO);
  if (!jid) {
    const err = new Error('no recipient: set WA_JS_TO or send "to"');
    err.code = 'NO_TO';
    throw err;
  }

  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => {
      const err = new Error(`send timed out after ${SEND_TIMEOUT_MS} ms`);
      err.code = 'TIMEOUT';
      reject(err);
    }, SEND_TIMEOUT_MS);
  });

  try {
    const result = await Promise.race([
      state.sock.sendMessage(jid, { text }),
      timeout,
    ]);
    return { to: jid, id: result?.key?.id || '' };
  } finally {
    clearTimeout(timer);
  }
}

// --------------------------------------------------------------------------- //
// http api
// --------------------------------------------------------------------------- //
function json(res, code, payload) {
  const body = Buffer.from(JSON.stringify(payload), 'utf8');
  res.writeHead(code, {
    'Content-Type': 'application/json',
    'Content-Length': body.length,
  });
  res.end(body);
}

function tokenOk(req) {
  if (INSECURE_DEV && !TOKEN) return true;
  const header = req.headers.authorization || '';
  const supplied = header.toLowerCase().startsWith('bearer ')
    ? header.slice(7).trim()
    : String(req.headers['x-auth-token'] || '').trim();
  if (!supplied) return false;
  const a = Buffer.from(supplied);
  const b = Buffer.from(TOKEN);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on('data', (chunk) => {
      size += chunk.length;
      if (size > MAX_BODY) {
        reject(Object.assign(new Error('body too large'), { code: 'TOO_LARGE' }));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

const server = http.createServer(async (req, res) => {
  const route = String(req.url || '/').split('?')[0];

  if (req.method === 'GET' && route === '/health') {
    json(res, 200, {
      ok: true,
      version: VERSION,
      connected: state.connected,
      pairing: state.pairing,
      user: state.user,
      sent: state.sent,
      failed: state.failed,
      last_error: state.lastError,
      since: new Date(state.started).toISOString(),
      time: new Date().toISOString(),
    });
    return;
  }

  if (!tokenOk(req)) {
    json(res, 401, { ok: false, error: 'bad token' });
    log(`${req.method} ${route} 401 ip=${req.socket.remoteAddress}`);
    return;
  }

  if (req.method === 'GET' && route === '/qr') {
    // Convenience for `curl` over SSH; the same code is printed on stdout.
    if (!state.lastQr) {
      json(res, 200, { ok: true, pairing: state.pairing, qr: '' });
      return;
    }
    json(res, 200, {
      ok: true,
      pairing: true,
      issued_at: new Date(state.qrAt).toISOString(),
      qr: state.lastQr,
    });
    return;
  }

  if (req.method === 'POST' && route === '/logout') {
    try {
      if (state.sock) await state.sock.logout();
      state.connected = false;
      state.pairing = true;
      state.user = '';
      json(res, 200, { ok: true, logged_out: true });
      log('logged out on request; delete the auth dir and restart to re-pair');
    } catch (err) {
      state.failed += 1;
      json(res, 502, { ok: false, error: err.message });
      log(`POST /logout 502 ${err.message}`);
    }
    return;
  }

  if (req.method === 'POST' && route === '/send') {
    let payload;
    try {
      payload = JSON.parse(await readBody(req));
    } catch (err) {
      const code = err.code === 'TOO_LARGE' ? 413 : 400;
      json(res, code, { ok: false, error: err.code === 'TOO_LARGE' ? 'body too large' : 'body is not JSON' });
      log(`POST /send ${code}`);
      return;
    }
    if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
      json(res, 400, { ok: false, error: 'body must be a JSON object' });
      log('POST /send 400 not an object');
      return;
    }

    const text = String(payload.text ?? '').trim();
    if (!text) {
      json(res, 400, { ok: false, error: "need 'text'" });
      log('POST /send 400 empty text');
      return;
    }
    if (text.length > MAX_TEXT) {
      json(res, 400, { ok: false, error: `text too long (${text.length} > ${MAX_TEXT})` });
      log('POST /send 400 text too long');
      return;
    }

    try {
      const result = await sendText(payload.to, text);
      state.sent += 1;
      json(res, 200, { ok: true, sent: true, to: result.to, id: result.id });
      log(`POST /send 200 to=${result.to} chars=${text.length} id=${result.id || '-'}`);
    } catch (err) {
      state.failed += 1;
      const map = { NOT_CONNECTED: 503, NO_TO: 400, TIMEOUT: 504 };
      const code = map[err.code] || 502;
      json(res, code, {
        ok: false,
        error: err.message,
        connected: state.connected,
        pairing: state.pairing,
      });
      log(`POST /send ${code} ${err.message}`);
    }
    return;
  }

  json(res, 404, { ok: false, error: 'not found' });
});

// --------------------------------------------------------------------------- //
// lifecycle
// --------------------------------------------------------------------------- //
async function shutdown(signal) {
  if (state.shuttingDown) return;
  state.shuttingDown = true;
  log(`${signal} - closing session`);
  try {
    if (state.sock) await state.sock.end(undefined);
  } catch (err) {
    log(`close failed: ${err.message}`);
  }
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(0), 3000).unref();
}

async function main() {
  fs.mkdirSync(AUTH_DIR, { recursive: true });
  server.listen(PORT, HOST, () => {
    log(`listening on http://${HOST}:${PORT} auth=${AUTH_DIR} to=${DEFAULT_TO || '(per-request)'}`);
  });
  try {
    await connect();
  } catch (err) {
    log(`initial connect failed: ${err.message}`);
    setTimeout(() => connect().catch((e) => log(`retry failed: ${e.message}`)), RECONNECT_MIN_MS);
  }
  process.on('SIGTERM', () => shutdown('SIGTERM'));
  process.on('SIGINT', () => shutdown('SIGINT'));
  process.on('unhandledRejection', (err) => log(`unhandled rejection: ${err && err.message}`));
}

main().catch((err) => {
  console.error('fatal:', err);
  process.exit(1);
});
