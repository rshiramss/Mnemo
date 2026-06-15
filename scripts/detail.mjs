// Higher-fidelity element crops so fine detail (type, spacing) is readable.
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'

const BASE = process.argv[2] || 'http://localhost:5173'
const OUT = '.shots'
mkdirSync(OUT, { recursive: true })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 })
const page = await ctx.newPage()
await page.goto(BASE, { waitUntil: 'networkidle' })
await sleep(1200)

await page.locator('header').first().screenshot({ path: `${OUT}/d-header.png` })

const panels = page.locator('section.panel')
const n = await panels.count()
for (let i = 0; i < n; i++) {
  await panels.nth(i).screenshot({ path: `${OUT}/d-panel-${i}.png` })
}

// Guard fired card detail
try {
  await page.getByRole('button', { name: /run guard check/i }).click()
  await sleep(900)
  await page.locator('article').filter({ hasText: 'guard fired' }).first().screenshot({ path: `${OUT}/d-guard-card.png` })
} catch (e) {
  console.log('guard card capture failed:', e.message)
}

// A single feed chunk card detail
try {
  await page.locator('section.panel').first().locator('article').first().screenshot({ path: `${OUT}/d-chunk.png` })
} catch (e) {
  console.log('chunk capture failed:', e.message)
}

await browser.close()
console.log('detail shots done')
