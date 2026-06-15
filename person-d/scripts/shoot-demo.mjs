// Capture the scripted Capture demo, stepping with the keyboard like a presenter.
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'

const BASE = process.argv[2] || 'http://localhost:5173'
const OUT = '.shots'
mkdirSync(OUT, { recursive: true })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })
const page = await ctx.newPage()
const errs = []
page.on('pageerror', (e) => errs.push(e.message))

await page.goto(BASE, { waitUntil: 'networkidle' })
await sleep(800)

await page.getByRole('button', { name: /run demo/i }).click()
await sleep(900)
await page.screenshot({ path: `${OUT}/demo-0-intro.png` })

const steps = ['1-convention', '2-deadend', '3-decision', '4-supersede', '5-dedup', '6-provenance']
for (const name of steps) {
  await page.keyboard.press('ArrowRight')
  await sleep(900)
  await page.screenshot({ path: `${OUT}/demo-${name}.png` })
  console.log('shot', name)
}

// Step back once to prove Prev works.
await page.keyboard.press('ArrowLeft')
await sleep(700)
await page.screenshot({ path: `${OUT}/demo-7-prev.png` })

await browser.close()
console.log('pageerrors:', errs.length ? errs : '(none)')
