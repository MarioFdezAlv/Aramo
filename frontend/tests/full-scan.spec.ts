import { test, expect } from '@playwright/test'

test('entry panel fits the reported laptop viewport and omits individual tool buttons', async ({ page }) => {
  await page.setViewportSize({ width: 1200, height: 662 })
  await page.goto('/?lang=ast')
  await expect(page.locator('.hero')).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  const box = await page.locator('.hero').boundingBox()
  expect(box!.y + box!.height).toBeLessThanOrEqual(662)
  await expect(page.locator('.tool-card, .tools-section')).toHaveCount(0)
  await page.screenshot({path: `../output/playwright/compact-hero-${test.info().project.name}.png`})
})
for (const path of ['/', '/herramientas/dns/']) {
  test(`form always requests all checks on ${path}`, async ({ page }) => {
    await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'test' } }))
    let requested = false
    await page.route('**/api/audits/?lang=*', route => {
      expect(route.request().postDataJSON().tool).toBe('all')
      requested = true
      return route.fulfill({status: 429, json: {detail: 'Límite de cinco auditorías por hora alcanzado.'}})
    })
    await page.goto(path)
    await page.getByLabel('¿Qué dominio quieres comprobar?').fill('example.com')
    await page.getByRole('button', {name:'Analizar dominio'}).click()
    await expect(page.getByRole('alert')).toBeVisible()
    expect(requested).toBe(true)
  })
}
