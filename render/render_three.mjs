// Three.js shot.html chunk renderer for GitHub Actions (and local).
// Contract (same as realistic-3d-explainers engine): shot.html sets
//   window.__info {fps, frames, width, height, duration}
//   window.__frame(i, type, quality) -> dataURL
//   window.__ready = true
// Usage:
//   node render/render_three.mjs --scene-dir scenes/demo3d --chunk 0 --chunks 4 --scale 0.5 --out out/chunk_000.mp4
// Browser: $CHROME_PATH or $R3D_BROWSER, else .browsers/ chrome-headless-shell, else system chrome/chromium.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const sceneDir = path.resolve(opt('scene-dir', 'scenes/demo3d'));
const chunk = parseInt(opt('chunk', '0'), 10);
const chunks = parseInt(opt('chunks', '1'), 10);
const scale = opt('scale', '0.5');
const rs = opt('rs', '');
const outFile = path.resolve(opt('out', 'out/chunk.mp4'));
if (!fs.existsSync(path.join(sceneDir, 'shot.html'))) { console.error('no shot.html in ' + sceneDir); process.exit(1); }
fs.mkdirSync(path.dirname(outFile), { recursive: true });

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.woff2': 'font/woff2', '.png': 'image/png', '.jpg': 'image/jpeg', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.css': 'text/css' };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const file = u.startsWith('/project/') ? path.join(sceneDir, u.slice(9)) : null;
  if (!file || !file.startsWith(sceneDir) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end('404 ' + u); }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
  fs.createReadStream(file).pipe(res);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const port = server.address().port;

function findBrowser() {
  for (const p of [process.env.CHROME_PATH, process.env.R3D_BROWSER]) if (p && fs.existsSync(p)) return p;
  const base = path.join(ROOT, '.browsers');
  if (fs.existsSync(base)) {
    const stack = [base];
    while (stack.length) {
      const d = stack.pop();
      for (const e of fs.readdirSync(d, { withFileTypes: true })) {
        const p = path.join(d, e.name);
        if (e.isDirectory()) stack.push(p);
        else if (e.name === 'chrome-headless-shell' || e.name === 'chrome') return p;
      }
    }
  }
  for (const p of ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser']) if (fs.existsSync(p)) return p;
  return null;
}
const exe = findBrowser();
if (!exe) { console.error('No chrome-headless-shell found. Run: npx @puppeteer/browsers install chrome-headless-shell@stable --path .browsers'); process.exit(1); }
console.log('browser: ' + exe);

const browser = await puppeteer.launch({ executablePath: exe, headless: 'new', protocolTimeout: 600000,
  args: ['--no-sandbox', '--disable-dev-shm-usage', '--ignore-gpu-blocklist', '--enable-gpu-rasterization', '--enable-unsafe-swiftshader', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--window-size=1200,1000'] });
const page = await browser.newPage();
// Serve three/fontsource from repo node_modules (pinned, offline) instead of CDN.
const CDN = [[/^https:\/\/cdn\.jsdelivr\.net\/npm\/three@[^/]+\//, 'node_modules/three/'],
             [/^https:\/\/cdn\.jsdelivr\.net\/npm\/@fontsource\/montserrat@[^/]+\//, 'node_modules/@fontsource/montserrat/'],
             [/^https:\/\/cdn\.jsdelivr\.net\/npm\/@fontsource\/anton@[^/]+\//, 'node_modules/@fontsource/anton/']];
await page.setRequestInterception(true);
page.on('request', req => {
  const u = req.url().split('?')[0];
  for (const [re, local] of CDN) if (re.test(u)) {
    const f = path.join(ROOT, local, u.replace(re, ''));
    if (fs.existsSync(f)) return req.respond({ status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', headers: { 'Access-Control-Allow-Origin': '*' }, body: fs.readFileSync(f) });
  }
  req.continue();
});
page.on('console', m => { const t = m.text(); if (!/GPU stall|Automatic fallback/.test(t)) console.log('[page]', t); });
let startupError = null;
page.on('pageerror', e => { console.error('[page error]', e.message); if (!startupError) startupError = e; });

await page.goto(`http://127.0.0.1:${port}/project/shot.html?scale=${scale}&render=1${rs ? '&rs=' + rs : ''}`, { waitUntil: 'load', timeout: 120000 });
for (const t0 = Date.now(); !(await page.evaluate(() => window.__ready === true)); await new Promise(r => setTimeout(r, 250))) {
  if (startupError) { console.error('startup failed'); await browser.close(); server.close(); process.exit(1); }
  if (Date.now() - t0 > 300000) { console.error('timed out waiting for window.__ready'); await browser.close(); server.close(); process.exit(1); }
}
const info = await page.evaluate(() => window.__info);
const gpu = await page.evaluate(() => { const c = document.createElement('canvas').getContext('webgl2'); const e = c && c.getExtension('WEBGL_debug_renderer_info'); return e ? c.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'unknown'; });
const total = info.frames;
const f0 = Math.floor(total * chunk / chunks), f1 = Math.floor(total * (chunk + 1) / chunks);
console.log(`renderer: ${gpu} | ${info.width}x${info.height} @ ${info.fps}fps, ${total} frames (${info.duration}s), scale ${scale}, chunk ${chunk}/${chunks} frames ${f0}..${f1}`);

const grab = async i => Buffer.from((await page.evaluate(i => window.__frame(i, 'image/jpeg', 0.95), i)).split(',')[1], 'base64');
const ff = spawn('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(info.fps), '-c:v', 'mjpeg', '-i', '-',
  '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', outFile],
  { stdio: ['pipe', 'inherit', 'inherit'] });
const t0 = Date.now();
for (let i = f0; i < f1; i++) {
  const buf = await grab(i);
  if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
  if ((i - f0) % 30 === 0) console.log(`frame ${i + 1}/${f1}  ${((Date.now() - t0) / (i - f0 + 1)).toFixed(0)} ms/frame`);
}
ff.stdin.end();
const code = await new Promise(r => ff.on('close', r));
await browser.close(); server.close();
if (code !== 0) { console.error('ffmpeg failed ' + code); process.exit(code); }
console.log(`done -> ${outFile} (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
