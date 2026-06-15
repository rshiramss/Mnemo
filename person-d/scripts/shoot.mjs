// Headless visual-QA capture for the Mnemo dashboard.
// Usage: node scripts/shoot.mjs [baseURL]   (default http://localhost:5173)
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'

const BASE = process.argv[2] || 'http://localhost:5173'
const OUT = '.shots'
mkdirSync(OUT, { recursive: true })

const logs = []
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const browser = await chromium.launch()

async function newPage(width, height) {
  const ctx = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: 2,
  })
  const page = await ctx.newPage()
  page.on('console', (m) => logs.push(`[${m.type()}] ${m.text()}`))
  page.on('pageerror', (e) => logs.push(`[pageerror] ${e.message}`))
  return { ctx, page }
}

async function shoot(page, name) {
  await page.screenshot({ path: `${OUT}/${name}.png` })
  console.log(`shot: ${name}.png`)
}

// ---- Desktop ----
{
  const { ctx, page } = await newPage(1440, 900)
  await page.goto(BASE, { waitUntil: 'networkidle' })
  await sleep(1200) // let the reveal stagger settle
  await shoot(page, '01-desktop-load')

  // Guard fire
  try {
    await page.getByRole('button', { name: /run guard check/i }).click()
    await sleep(900)
    await shoot(page, '02-guard-fired')
  } catch (e) {
    logs.push(`[interaction] guard click failed: ${e.message}`)
  }

  // Feed filter -> decision
  try {
    await page.getByRole('button', { name: /^decision/i }).first().click()
    await sleep(400)
    await shoot(page, '03-feed-filter-decision')
  } catch (e) {
    logs.push(`[interaction] filter click failed: ${e.message}`)
  }

  // Repo switch
  try {
    const select = page.locator('select').first()
    await select.selectOption('demo/checkout-web')
    await sleep(700)
    await shoot(page, '04-repo-checkout-web')
  } catch (e) {
    logs.push(`[interaction] repo switch failed: ${e.message}`)
  }

  // Wait for a streamed chunk to animate in (seed mode trickles them ~6.5s)
  try {
    await page.locator('select').first().selectOption('demo/payments')
    await sleep(7500)
    await shoot(page, '05-feed-streamed')
  } catch (e) {
    logs.push(`[interaction] stream wait failed: ${e.message}`)
  }

  await ctx.close()
}

// ---- Mobile ----
{
  const { ctx, page } = await newPage(390, 844)
  await page.goto(BASE, { waitUntil: 'networkidle' })
  await sleep(1200)
  await shoot(page, '06-mobile-load')
  await ctx.close()
}

await browser.close()

console.log('\n===== CONSOLE / PAGE ERRORS =====')
if (logs.length === 0) console.log('(none)')
else logs.forEach((l) => console.log(l))
