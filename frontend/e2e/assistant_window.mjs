// The assistant's window (2026-12-30): both tabs for staff, the one for students, on a computer and on a phone. Looks for what may
// never stand in it (file names, paths, search steps) and for text that runs out of the window. Pictures on request.
//   E2E_EMAIL=... E2E_STUDENT=... E2E_PASSWORD=... node e2e/assistant_window.mjs <base of a TEST copy> [folder for pictures]
import { chromium } from 'playwright-core'

const [BASE, SHOTS] = process.argv.slice(2)
if (!BASE || /:(80|443|8000|8080|8443|5173)(\/|$)/.test(BASE)) { console.error('usage: see the first lines; a test copy only'); process.exit(2) }
const LEAK = /\b(?:docs|tools|backend|frontend|firmware|reports)\/\w|\b[\w-]+\.(?:py|md|tsx?|ino|json|ya?ml|bat)\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|instant:|Route:|Sources searched|SOURCE-CODE|\*\*/
let bad = 0
const check = (name, ok, more = '') => { if (!ok) bad++; console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${more ? ': ' + more : ''}`) }

async function ask(p, dlg, q) {
  const box = dlg.locator('textarea:visible, input[type=text]:visible, input:not([type]):visible').last()
  await box.fill(q)
  await box.press('Enter')
  await dlg.locator(`text=${q}`).last().waitFor({ timeout: 8000 })
  await p.waitForFunction(() => !document.querySelector('[role=dialog] [data-busy="1"], [role=dialog] .animate-pulse, [role=dialog] .animate-spin'), null, { timeout: 60000 })
  await p.waitForTimeout(350)
}

async function visit(name, view, email, tabs) {
  const b = await chromium.launch({ channel: 'chrome' })
  const c = await b.newContext(view), p = await c.newPage(), errors = []
  p.on('pageerror', e => errors.push(String(e))); p.on('console', m => m.type() === 'error' && errors.push(m.text()))
  p.on('response', r => r.status() >= 500 && errors.push(`${r.status()} ${new URL(r.url()).pathname}`))
  await p.goto(`${BASE}/login`)
  await p.fill('#email', email); await p.fill('#password', process.env.E2E_PASSWORD)
  await p.click('button[type=submit]'); await p.waitForURL(u => !u.pathname.startsWith('/login'))
  await p.goto(`${BASE}/`)                                      // the welcome page has no assistant
  await p.click('[aria-label="Open AI assistant"]', { timeout: 20000 })
  const staff = tabs.length > 1
  if (staff) await p.locator('[role=menuitem]', { hasText: 'Lab data' }).click()
  const dlg = p.locator('[role=dialog][aria-label="AI assistant"]')
  await dlg.waitFor({ state: 'visible' })
  await p.waitForTimeout(400)
  const inside = () => p.evaluate(() => !!document.activeElement?.closest('[role=dialog][aria-label="AI assistant"]'))
  check(`${name}: the keyboard is in the window after opening`, await inside())
  check(`${name}: new answers are announced`, await dlg.locator('[role=log][aria-live=polite]').count() === tabs.length)
  await p.keyboard.press('Escape'); await p.waitForTimeout(400)
  check(`${name}: and back at the button after closing`, await p.evaluate(() => document.activeElement?.getAttribute('aria-label') === 'Open AI assistant'))
  await p.click('[aria-label="Open AI assistant"]')
  if (staff) await p.locator('[role=menuitem]', { hasText: 'Lab data' }).click()
  await dlg.waitFor({ state: 'visible' })
  for (const [tab, qs] of tabs) {
    if (staff) await dlg.locator('[role=tab]', { hasText: tab }).click()
    if (SHOTS) await p.screenshot({ path: `${SHOTS}/${name}_${tab.split(' ')[0]}_empty.png` })
    for (const [i, q] of qs.entries()) {
      await ask(p, dlg, q)
      const text = await dlg.innerText()
      check(`${name}, ${tab}: no file name, path or search step after "${q}"`, !LEAK.test(text), (text.match(LEAK) || [''])[0])
      if (SHOTS) await p.screenshot({ path: `${SHOTS}/${name}_${tab.split(' ')[0]}_${i + 1}.png` })
    }
    if (staff && tab === 'Lab data') {                        // unsure: it asks back, and one tap on an offered question answers it
      await ask(p, dlg, UNSURE)
      const offer = dlg.locator('button', { hasText: 'How much did the project cost?' })
      check(`${name}, ${tab}: asks back and offers the closest questions`, await offer.count() === 1 && /not sure/.test(await dlg.innerText()))
      if (SHOTS) await p.screenshot({ path: `${SHOTS}/${name}_asks_back.png` })
      await offer.click()
      const said = await dlg.locator('text=/project documents give no total/').last().waitFor({ timeout: 15000 }).then(() => true, () => false)
      check(`${name}, ${tab}: one tap gives the answer`, said)
    }
    const wide = await dlg.evaluate(d => [...d.querySelectorAll('*')].filter(e => e.offsetParent && e.getBoundingClientRect().right > d.getBoundingClientRect().right + 1).length)
    check(`${name}, ${tab}: nothing runs out of the window`, wide === 0, String(wide))
  }
  check(`${name}: no error in the page`, errors.length === 0, errors.slice(0, 2).join(' | '))
  await b.close()
}

const LAB = ['Where is the UR5e?', 'How many screws are left, and how reliable is the estimate?', 'Where is Nobody Mockwell?', 'What needs attention?']
const KNOW = ['How do we count screws?', 'How did we verify the camera identity system?', 'How does two-factor door authentication work?', 'Is the UR5e online?']
const UNSURE = 'what does the lab cost'
const OWN = ['When is my next booking?', 'How do I open the door?', 'Who is in the lab?', 'Where is the UR5e?']
const DESK = { viewport: { width: 1366, height: 820 } }, PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
await Promise.all([visit('staff', DESK, process.env.E2E_EMAIL, [['Lab data', LAB], ['Project knowledge', KNOW]]), visit('student', DESK, process.env.E2E_STUDENT, [['Lab data', OWN]])])
await Promise.all([visit('staff_phone', PHONE, process.env.E2E_EMAIL, [['Lab data', LAB], ['Project knowledge', KNOW]]), visit('student_phone', PHONE, process.env.E2E_STUDENT, [['Lab data', OWN]])])
process.exit(bad ? 1 : 0)
