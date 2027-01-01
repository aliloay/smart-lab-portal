// The phone scan on the page, measured with a fake camera (2026-12-30): does the frame sit on the marker, also after the
// phone is turned; how old is what is drawn; what happens when the camera or the server goes away.
//   E2E_EMAIL=... E2E_PASSWORD=... node e2e/scan_measure.mjs <base> <still.mjpeg> <moving.mjpeg> <gone.mjpeg> "<name>" [folder for pictures]
// The clips come from tools/assistant_eval/make_clip.py. The account has to be an administrator of a TEST copy (the page
// gives its measured values to administrators only). A fake camera proves the page, not a real phone. Exit 1 = a check failed.
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { chromium } from 'playwright-core'

const jsQR = createRequire(import.meta.url)('jsqr').default ?? createRequire(import.meta.url)('jsqr')
const [BASE, STILL, MOVING, GONE, NAME, SHOTS] = process.argv.slice(2)
if (!GONE || !NAME || /:(80|443|8000|8080|8443|5173)(\/|$)/.test(BASE)) { console.error('usage: see the first lines; a test copy only'); process.exit(2) }
const checks = [], values = {}
const check = (name, ok, value = '') => { checks.push({ name, ok: !!ok, value }); console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${value !== '' ? ': ' + value : ''}`) }
const pct = (v, p) => { const s = [...v].sort((a, b) => a - b); return s.length ? s[Math.min(s.length - 1, Math.ceil(p / 100 * s.length) - 1)] : null }
const PHONE = { width: 412, height: 915 }
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'      // a phone's back camera is not mirrored

async function open(clip) {
  const b = await chromium.launch({ channel: 'chrome', args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', `--use-file-for-fake-video-capture=${clip}`] })
  const p = await (await b.newContext({ viewport: PHONE, userAgent: ANDROID, isMobile: true, hasTouch: true, deviceScaleFactor: 2 })).newPage()
  await p.addInitScript(() => {
    const md = navigator.mediaDevices, orig = md.getUserMedia.bind(md)
    md.getUserMedia = async c => { const s = await orig(c); window.__cam = s; return s }
  })
  await p.goto(`${BASE}/login`)
  await p.fill('#email', process.env.E2E_EMAIL); await p.fill('#password', process.env.E2E_PASSWORD)
  await p.click('button[type=submit]'); await p.waitForURL(u => !u.pathname.startsWith('/login'))
  await p.goto(`${BASE}/scan`)
  await p.waitForSelector('button:has-text("Start camera")')
  return { b, p, pin: p.locator(`button.absolute:has-text("${NAME}")`).first() }
}
const start = async ({ p, pin }) => { const t = Date.now(); await p.click('button:has-text("Start camera")'); 
  try { await pin.waitFor({ state: 'visible', timeout: 15000 }) } catch (e) { if (SHOTS) await p.screenshot({ path: `${SHOTS}/scan_no_marker.png` }); throw e }
  return Date.now() - t }

// the green frame the page draws and the marker in the very same picture, both in screen pixels
async function both(p) {
  const r = await p.evaluate(() => {
    const v = document.querySelector('video'), c = document.querySelector('video + canvas')
    const W = v.offsetWidth, H = v.offsetHeight, k = Math.min(W / v.videoWidth, H / v.videoHeight)
    const o = c.getContext('2d').getImageData(0, 0, c.width, c.height), dpr = c.width / W
    const g = document.createElement('canvas'); g.width = v.videoWidth; g.height = v.videoHeight
    const x = g.getContext('2d'); x.drawImage(v, 0, 0)
    const d = x.getImageData(0, 0, g.width, g.height).data
    let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1
    for (let i = 0; i < o.data.length; i += 4) {
      if (o.data[i + 3] < 200 || Math.abs(o.data[i] - 16) > 24 || Math.abs(o.data[i + 1] - 185) > 24 || Math.abs(o.data[i + 2] - 129) > 24) continue
      const px = (i / 4) % o.width, py = Math.floor(i / 4 / o.width)
      if (px < x0) x0 = px; if (px > x1) x1 = px; if (py < y0) y0 = py; if (py > y1) y1 = py
    }
    let s = ''; for (let i = 0; i < d.length; i += 32768) s += String.fromCharCode(...d.subarray(i, i + 32768))
    return { frame: x1 < 0 ? null : [x0 / dpr, y0 / dpr, x1 / dpr, y1 / dpr], w: g.width, h: g.height, k, ox: (W - v.videoWidth * k) / 2, oy: (H - v.videoHeight * k) / 2, raw: btoa(s) }
  })
  const q = jsQR(new Uint8ClampedArray(Buffer.from(r.raw, 'base64')), r.w, r.h, { inversionAttempts: 'dontInvert' })
  if (!r.frame || !q) return null
  const c = [q.location.topLeftCorner, q.location.topRightCorner, q.location.bottomRightCorner, q.location.bottomLeftCorner]
  const real = [Math.min(...c.map(a => a.x)) * r.k + r.ox, Math.min(...c.map(a => a.y)) * r.k + r.oy, Math.max(...c.map(a => a.x)) * r.k + r.ox, Math.max(...c.map(a => a.y)) * r.k + r.oy]
  const mid = a => [(a[0] + a[2]) / 2, (a[1] + a[3]) / 2]
  return { off: Math.hypot(mid(real)[0] - mid(r.frame)[0], mid(real)[1] - mid(r.frame)[1]), size: real[2] - real[0] }
}

// ------------------------------------------------------------------ 1. a phone held still
async function still() {
  const s = await open(STILL), { b, p, pin } = s
  try {
    values.first_card_ms = await start(s)
    check('marker found and its live card shown', values.first_card_ms < 6000, `${values.first_card_ms} ms after Start`)
    for (const [name, size] of [['phone upright', PHONE], ['phone turned', { width: 915, height: 412 }], ['tablet', { width: 768, height: 1024 }], ['upright again', PHONE]]) {
      await p.setViewportSize(size); await p.waitForTimeout(900)
      const m = await both(p)
      check(`frame sits on the marker, ${name}`, m && m.off <= 3, m ? `${m.off.toFixed(1)} px beside it` : 'no frame')
      if (SHOTS) await p.screenshot({ path: `${SHOTS}/scan_${name.replace(/ /g, '_')}.png` })
    }
    const at = []
    for (let i = 0; i < 30; i++) { at.push(await pin.evaluate(e => { const r = e.getBoundingClientRect(); return [r.x, r.y] })); await p.waitForTimeout(100) }
    const jitter = Math.max(...at.map(a => Math.hypot(a[0] - at[0][0], a[1] - at[0][1])))
    check('label does not shake on a still picture', jitter <= 3, `at most ${jitter.toFixed(1)} px in 3 s`)
    const ask = async q => {
      const n = await p.locator('[data-turn]').count()
      await p.fill('input[aria-label="Question about the picture"]', q); const t = Date.now(); await p.click('button[aria-label="Ask"]')
      await p.waitForFunction(k => (document.querySelectorAll('[data-turn]')[k]?.children[1]?.textContent ?? '').length > 5, n, { timeout: 30000 })
      return { ms: Date.now() - t, text: await p.locator('[data-turn]').nth(n).innerText() }
    }
    const what = await ask('What is this?'), on = await ask('Is it online?')
    check('"What is this?" names the thing', what.text.toLowerCase().includes(NAME.toLowerCase()), `${what.ms} ms`)
    check('"Is it online?" is answered from the records', /\bonline\b|\boffline\b/i.test(on.text) && /last reported/i.test(on.text), `${on.ms} ms`)
    if (SHOTS) await p.screenshot({ path: `${SHOTS}/scan_answers.png`, fullPage: true })
    await p.waitForTimeout(4000)
    values.still = await p.evaluate(() => window.smartlabScan())
    // the server's detector goes away: the marker keeps working, the page says it, and it comes back by itself
    await p.route('**/api/scan/{appearance,people}', r => r.abort())
    await p.waitForTimeout(3500)
    check('server without a detector: the marker still works', await pin.isVisible())
    await p.unroute('**/api/scan/{appearance,people}')
    // the camera goes away: nothing old may stay on the picture
    await p.evaluate(() => { const t = window.__cam.getVideoTracks()[0]; t.stop(); t.dispatchEvent(new Event('ended')) })
    await p.waitForTimeout(600)
    check('camera unplugged: the page says so and shows no old label', await p.locator('text=The camera was disconnected').isVisible() && await pin.count() === 0)
    values.again_ms = await start(s)
    check('camera back: found again after Start', values.again_ms < 6000, `${values.again_ms} ms`)
    let after = 0; const count = r => { if (r.url().includes('/api/scan/')) after++ }
    await p.click('button:has-text("Stop") >> nth=0'); await p.waitForTimeout(300); p.on('request', count); await p.waitForTimeout(2000)
    check('Stop releases the camera and asks nothing more', after === 0 && await p.evaluate(() => window.__cam.getVideoTracks().every(t => t.readyState === 'ended')), `${after} requests`)
  } finally { await b.close() }
}

// ------------------------------------------------------------------ 2. a phone that moves in the hand
async function moving() {
  const s = await open(MOVING), { b, p } = s
  try {
    await start(s)
    const off = []; let size = 0
    for (let i = 0; i < 24; i++) { const m = await both(p); if (m) { off.push(m.off); size = m.size } await p.waitForTimeout(170) }
    values.moving = { ...await p.evaluate(() => window.smartlabScan()), beside_px: { p50: +pct(off, 50).toFixed(1), p95: +pct(off, 95).toFixed(1), n: off.length }, marker_px: Math.round(size) }
    check('frame follows a moving marker', off.length >= 12 && pct(off, 95) <= size * 0.5, `half of the time within ${pct(off, 50).toFixed(1)} px, 95 % within ${pct(off, 95).toFixed(1)} px of a marker of ${Math.round(size)} px`)
  } finally { await b.close() }
}

// ------------------------------------------------------------------ 3. the marker leaves the picture
async function gone() {
  const s = await open(GONE), { b, p, pin } = s, clip = JSON.parse(readFileSync(GONE.replace(/\.mjpeg$/, '.json'), 'utf8'))
  try {
    await start(s)
    const seen = []; const t0 = Date.now()
    while (Date.now() - t0 < clip.seconds * 2100) { seen.push([Date.now() - t0, await pin.isVisible().catch(() => false)]); await p.waitForTimeout(60) }
    const runs = []; let from = null
    seen.forEach(([t, v], i) => { if (v && from === null && i > 0 && !seen[i - 1][1]) from = t; if (!v && from !== null) { runs.push(t - from); from = null } })
    const hold = runs.length ? Math.max(...runs) - clip.gone_after * 1000 : null
    values.label_stays_ms = hold
    check('label goes when the marker is gone', hold !== null && hold <= 2200, hold === null ? 'never went' : `${Math.round(hold)} ms after it`)
  } finally { await b.close() }
}

const jobs = [...await Promise.allSettled([still()]), ...await Promise.allSettled([moving(), gone()])]     // the times are taken alone
jobs.forEach((j, i) => { if (j.status === 'rejected') check(['still', 'moving', 'gone'][i] + ' finished', false, String(j.reason).slice(0, 220)) })
console.log(JSON.stringify(values, null, 1))
const bad = checks.filter(c => !c.ok).length
console.log(bad ? `FAIL: ${bad} of ${checks.length} checks` : `PASS: ${checks.length} checks`)
process.exit(bad ? 1 : 0)
