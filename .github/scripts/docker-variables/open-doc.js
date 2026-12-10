#!/usr/bin/env node
// Open one document in ONLYOFFICE Docs through the test example and wait for the editor event:
// onDocumentReady = opened, onError = failed. The example creates a new docx from its sample (editor?fileExt=docx),
// so nothing is uploaded. Used by dev-Docker-variables (S2 compose, S4 own certificates): opening the document is
// what proves the DB / Redis / RabbitMQ / JWT / secure link / NODE_EXTRA_CA_CERTS settings really work together.
//
// Env:
//   DS_URL         http(s)://<host>[:port] of the DS (example at /example/)
//   HOST_RULES     optional Chrome --host-resolver-rules, e.g. "MAP testsrv.local 127.0.0.1" (own certificate names)
//   OUT_FILE       optional, a screenshot goes to <OUT_FILE>.png and the result JSON to OUT_FILE
// puppeteer comes from .github/scripts/dev-srv-features (npm ci there), found through NODE_PATH.
// The browser ignores certificate errors: it is not under test here, the DS side of TLS is.
// Exit code: 0 - the document opened, 1 - it did not.
'use strict';
const fs = require('fs');

const DS_URL = (process.env.DS_URL || '').replace(/\/+$/, '');
const OUT_FILE = process.env.OUT_FILE || '';
if (!DS_URL) { console.error('DS_URL is not set'); process.exit(2); }
const puppeteer = require('puppeteer');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Runs in the page before its scripts: wraps new DocsAPI.DocEditor(...) to add onDocumentReady / onError
function hookDocEditor() {
  if (window.top !== window) return;
  window.__ds = { ready: false, error: null };
  let api;
  Object.defineProperty(window, 'DocsAPI', { configurable: true, get: () => api, set: (v) => {
    api = v;
    let editor;
    Object.defineProperty(v, 'DocEditor', { configurable: true, get: () => editor, set: (E) => {
      editor = new Proxy(E, { construct(target, args) {
        const cfg = args[1] || {};
        const ev = cfg.events = cfg.events || {};
        const ready = ev.onDocumentReady, error = ev.onError;
        ev.onDocumentReady = function () { window.__ds.ready = true; return ready && ready.apply(this, arguments); };
        ev.onError = function (e) {
          window.__ds.error = JSON.stringify((e && e.data) || e);
          return error && error.apply(this, arguments);
        };
        return Reflect.construct(target, args);
      } });
    } });
  } });
}

(async () => {
  const args = ['--no-sandbox', '--ignore-certificate-errors'];
  if (process.env.HOST_RULES) args.push(`--host-resolver-rules=${process.env.HOST_RULES}`);
  const browser = await puppeteer.launch({ headless: true, acceptInsecureCerts: true, args });
  const result = { url: `${DS_URL}/example/editor?fileExt=docx`, ready: false, error: null, ms: 0 };
  const t0 = Date.now();
  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1366, height: 900 });
    await page.evaluateOnNewDocument(hookDocEditor);
    const resp = await page.goto(result.url, { waitUntil: 'networkidle2', timeout: 180000 });
    result.status = resp ? resp.status() : null;
    const deadline = Date.now() + 120000;
    let st = null;
    while (Date.now() < deadline) {
      st = await page.evaluate(() => window.__ds || null).catch(() => null);
      if (st && (st.ready || st.error)) break;
      await sleep(500);
    }
    st = st || { ready: false, error: 'no DocEditor in the page' };
    result.ready = !!st.ready && !st.error;
    result.error = st.error || (st.ready ? null : 'no onDocumentReady in 120 s');
    if (OUT_FILE) await page.screenshot({ path: `${OUT_FILE}.png` }).catch(() => {});
  } catch (e) {
    result.error = String(e && e.message || e);
  } finally {
    result.ms = Date.now() - t0;
    await browser.close().catch(() => {});
  }
  console.log(JSON.stringify(result));
  if (OUT_FILE) fs.writeFileSync(OUT_FILE, JSON.stringify(result, null, 2));
  process.exit(result.ready ? 0 : 1);
})();
