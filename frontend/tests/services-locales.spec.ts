import { test, expect } from '@playwright/test'
import fs from 'node:fs'
const copy = JSON.parse(fs.readFileSync('src/service-copy.json', 'utf8')) as Record<string, any>
const languages = ['es', 'ca', 'gl', 'eu', 'oc', 'ast', 'en', 'fr', 'de', 'pt', 'it', 'nl', 'pl', 'ar', 'zh', 'ja', 'ko']
for (const lang of languages) {
  test(`services, contact and summary translated in ${lang}`, async ({ page }) => {
    const messages = JSON.parse(fs.readFileSync(`src/locales/${lang}.json`, 'utf8'))
    const errors: string[] = []
    page.on('pageerror', error => errors.push(error.message))
    await page.route('**/api/site/', route => route.fulfill({ json: { site: { origin: 'https://example.com', owner: 'Example', email: 'test@example.com', repository: '', offers: [], pages: {} } } }))
    await page.goto(`/?lang=${lang}`)
    await expect(page.locator('h1')).toHaveText(messages[copy.title])
    await expect(page.locator('.service-paths')).toHaveAttribute('lang', lang)
    await expect(page.locator('.service-paths')).toHaveAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr')
    for (const source of [...copy.titles, ...copy.descriptions, ...copy.scopes, copy.limits]) {
      await expect(page.locator('.service-paths')).toContainText(messages[source])
    }
    await expect(page.locator('#contact-reason option')).toHaveText(copy.options.map((key: string) => messages[key]))
    await expect(page.locator('label[for=contact-domain]')).toHaveText(messages[copy.domain])
    await expect(page.locator('label[for=contact-message]')).toHaveText(messages[copy.message])
    await expect(page.locator('.contact-form')).toHaveAttribute('lang', lang)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    if (lang === 'ar') await page.screenshot({path: `../output/playwright/services-ar-${test.info().project.name}.png`, fullPage: true})
    const id = '32f2bf1c-26f0-4ec7-8714-d5dc649a209c'
    await page.route(`**/api/audits/${id}/?lang=*`, route => route.fulfill({json: {
      id, domain: 'example.com', tool: 'all', state: 'completed', progress: 100, cached: false,
      findings: [], score: { value: null, coverage: 0, assessed: 0, total: 0 }, error: ''
    }}))
    await page.goto(`/auditoria/?id=${id}&lang=${lang}`)
    await expect(page.locator('.friendly-summary')).toHaveAttribute('lang', lang)
    await expect(page.locator('.friendly-summary h2')).toHaveText(messages[copy.summary])
    await expect(page.locator('.friendly-summary')).toContainText(messages[copy.unknown])
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    expect(errors).toEqual([])
  })
}
