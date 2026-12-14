// Run from frontend: node scripts/social-card.mjs (requires Playwright Chromium).
// Deliberately not run during Docker builds: the generated PNG is a versioned asset.
import { chromium } from 'playwright'
import { readFile, mkdir } from 'node:fs/promises'
const font = (await readFile('public/fonts/PeachyRebelsRegular-wo8g9.ttf')).toString('base64')
await mkdir('public/social', { recursive: true })
const browser = await chromium.launch()
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 })
  await page.setContent(`<style>@font-face{font-family:brand;src:url(data:font/ttf;base64,${font})}*{box-sizing:border-box}body{margin:0;background:#17151a;color:#fff;font-family:Arial}main{height:630px;padding:74px 90px;background:radial-gradient(ellipse at 85% 20%,#653347,transparent 65%);border-bottom:12px solid #a34c70}.logo{font:138px brand;line-height:1}.stamp{font:32px brand;margin:6px 0 70px 165px;color:#fff}p{font-size:27px;letter-spacing:3px;color:#e3bacb}.line{width:90px;height:4px;background:#d78cab;margin:35px 0}</style><main><div class=logo>Aramo</div><div class=stamp>fecho n’Asturies</div><div class=line></div><p>DNS · SPF · DKIM · DMARC · TLS · HTTP</p></main>`)
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: 'public/social/aramo.png' })
} finally { await browser.close() }
