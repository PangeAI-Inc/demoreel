import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const [deps, url, stepsFile, out, w = '1600', h = '900'] = process.argv.slice(2);
const require = createRequire(path.join(deps, 'x.js'));
const puppeteer = require('puppeteer-core');
const W = +w, H = +h;
const chrome = process.env.CHROME_PATH || [
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  '/Applications/Arc.app/Contents/MacOS/Arc',
  '/Applications/Vivaldi.app/Contents/MacOS/Vivaldi',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge', '/usr/bin/brave-browser',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe',
].find((p) => fs.existsSync(p));
if (!chrome) { console.error('No browser found; set CHROME_PATH to any Chromium-based browser'); process.exit(1); }

const steps = JSON.parse(fs.readFileSync(stepsFile, 'utf8'));
const frames = out.replace(/\.mp4$/, '_frames');
fs.rmSync(frames, { recursive: true, force: true }); fs.mkdirSync(frames, { recursive: true });

const browser = await puppeteer.launch({ executablePath: chrome, headless: true, args: ['--hide-scrollbars', '--force-device-scale-factor=2'] });
const page = await browser.newPage();
await page.setViewport({ width: W, height: H, deviceScaleFactor: 2 });
if (process.env.HV_SCHEME) await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: process.env.HV_SCHEME }]);
await page.goto(url, { waitUntil: 'networkidle2', timeout: 60000 });

await page.evaluate(() => {
  const c = document.createElement('div');
  c.id = '__hv_cur';
  c.innerHTML = '<svg width="30" height="30" viewBox="0 0 64 64"><path d="M10 4l40 34H30l-10 20z" fill="#111" stroke="#fff" stroke-width="4" stroke-linejoin="round"/></svg>';
  c.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;transform:translate(-200px,-200px);transition:scale .08s';
  document.documentElement.appendChild(c);
  addEventListener('mousemove', (e) => { c.style.transform = `translate(${e.clientX - 4}px,${e.clientY - 2}px)`; }, true);
  addEventListener('mousedown', () => { c.style.scale = '0.82'; }, true);
  addEventListener('mouseup', () => { c.style.scale = '1'; }, true);
});

const cdp = await page.createCDPSession();
const meta = [];
let n = 0;
cdp.on('Page.screencastFrame', async (f) => {
  const name = String(n++).padStart(6, '0') + '.jpg';
  fs.writeFileSync(path.join(frames, name), Buffer.from(f.data, 'base64'));
  meta.push({ name, t: f.metadata.timestamp });
  try { await cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }); } catch {}
});
const lateStart = steps.some((s) => s.start);
let t0 = Date.now() / 1000, recording = false;
async function startRec() { recording = true; await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 96, everyNthFrame: 1 }); t0 = Date.now() / 1000; }
if (!lateStart) await startRec();
const marks = [], crops = {};
const sleep = (s) => new Promise((r) => setTimeout(r, s * 1000));
let pos = [W * 0.72, H * 0.86];
await page.mouse.move(...pos);

async function point(T) {
  if (Array.isArray(T)) return T;
  const p = await page.evaluate((T) => {
    let el;
    if (T.startsWith('text=')) {
      const want = T.slice(5).trim().toLowerCase();
      const txt = (e) => (e.innerText || e.value || e.getAttribute('aria-label') || '').trim().toLowerCase();
      const vis = (q) => [...document.querySelectorAll(q)].filter((e) => e.offsetParent !== null);
      const act = vis('button,a,[role=button],[role=tab],[role=menuitem],[role=option],label,summary,input,select');
      const any = vis('h1,h2,h3,h4,p,li,td,th,span,div');
      el = act.find((e) => txt(e) === want) || act.find((e) => txt(e).includes(want))
        || any.filter((e) => txt(e) === want).pop() || any.filter((e) => txt(e).includes(want)).pop();
    } else el = document.querySelector(T);
    if (!el) return null;
    let r = el.getBoundingClientRect();
    if (r.top < 0 || r.bottom > innerHeight || r.left < 0 || r.right > innerWidth) { el.scrollIntoView({ block: 'center', behavior: 'instant' }); r = el.getBoundingClientRect(); }
    return [r.left + r.width / 2, r.top + r.height / 2];
  }, T);
  if (!p) throw new Error('target not found: ' + T);
  return p;
}
async function glide(T) {
  const [x, y] = await point(T);
  const [x0, y0] = pos, N = 28;
  for (let i = 1; i <= N; i++) {
    const k = i / N, e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
    await page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e);
    await sleep(0.016);
  }
  pos = [x, y];
}

for (const s of steps) {
  try {
    if (s.wait != null) await sleep(s.wait);
    else if (s.move) await glide(s.move);
    else if (s.hover) { await glide(s.hover); await sleep(0.3); }
    else if (s.click) { await glide(s.click); await sleep(0.12); await page.mouse.down(); await sleep(0.07); await page.mouse.up(); }
    else if (s.drag) { await glide(s.drag[0]); await page.mouse.down(); await glide(s.drag[1]); await page.mouse.up(); }
    else if (s.type != null) await page.keyboard.type(s.type, { delay: s.delay ?? 45 });
    else if (s.press) await page.keyboard.press(s.press);
    else if (s.scroll != null) { const N = 24; for (let i = 0; i < N; i++) { await page.mouse.wheel({ deltaY: s.scroll / N }); await sleep(0.016); } }
    else if (s.focus) {
      const r = await page.evaluate((q) => { const e = document.querySelector(q); if (!e) return null; e.scrollIntoView({ block: 'center', behavior: 'instant' }); const b = e.getBoundingClientRect(); return [b.width, b.height, b.left, b.top]; }, s.focus);
      if (!r) throw new Error('focus target not found: ' + s.focus);
      const pad = s.pad || 0;
      r[0] += 2 * pad; r[1] += 2 * pad; r[2] -= pad; r[3] -= pad;
      if (s.aspect) {
        const [aw, ah] = String(s.aspect).split(':').map(Number), want = aw / ah;
        if (r[0] / r[1] > want) { const nh = Math.min(H, r[0] / want); r[3] -= (nh - r[1]) / 2; r[1] = nh; }
        else { const nw = Math.min(W, r[1] * want); r[2] -= (nw - r[0]) / 2; r[0] = nw; }
      }
      r[0] = Math.min(r[0], W); r[1] = Math.min(r[1], H);
      r[2] = Math.min(Math.max(0, r[2]), W - r[0]); r[3] = Math.min(Math.max(0, r[3]), H - r[1]);
      const ev = (v) => Math.floor(v * 2 / 2) * 2;
      crops[s.focus] = `${ev(r[0])}:${ev(r[1])}:${ev(Math.max(0, r[2]))}:${ev(Math.max(0, r[3]))}`;
    }
    else if (s.eval) await page.evaluate(s.eval);
    else if (s.start) { if (!recording) await startRec(); }
    else if (s.mark) marks.push({ mark: s.mark, t: +(Date.now() / 1000 - t0).toFixed(2) });
  } catch (e) { console.error('step failed', JSON.stringify(s), e.message); }
}
await sleep(0.4);
if (!recording) { console.error('nothing recorded: the step list never reached {"start": true}'); await browser.close(); process.exit(1); }
await cdp.send('Page.stopScreencast');
await browser.close();

if (meta.length < 2) { console.error('no frames captured'); process.exit(1); }
const q = (p) => p.replace(/'/g, "'\\''");
let list = '';
for (let i = 0; i < meta.length; i++) {
  const d = i + 1 < meta.length ? Math.max(0.001, meta[i + 1].t - meta[i].t) : 0.3;
  list += `file '${q(path.join(frames, meta[i].name))}'\nduration ${d.toFixed(4)}\n`;
}
list += `file '${q(path.join(frames, meta[meta.length - 1].name))}'\n`;
const lf = path.join(frames, 'list.txt');
fs.writeFileSync(lf, list);
const r = spawnSync('ffmpeg', ['-y', '-f', 'concat', '-safe', '0', '-i', lf, '-vf', 'fps=30,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p', '-c:v', 'libx264', '-crf', '12', '-preset', 'medium', out], { encoding: 'utf8' });
if (r.status !== 0) { console.error(r.stderr.slice(-1500)); process.exit(1); }
fs.rmSync(frames, { recursive: true, force: true });
const shift = meta[0].t - t0;
console.log(JSON.stringify({ out, marks: marks.map((m) => ({ mark: m.mark, t: Math.max(0, +(m.t - shift).toFixed(2)) })), crops }));
