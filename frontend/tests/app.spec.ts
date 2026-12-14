import { test, expect } from '@playwright/test'

test('home stays dark, navigation and responsive layout', async ({ page }, testInfo) => {
  await page.addInitScript(() => localStorage.setItem('aramo-theme', 'light'))
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /Que tu web y tu correo funcionen bien/ })).toBeVisible()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await expect(page.getByRole('button', { name: /Activar modo/ })).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy()
  await page.screenshot({ path: `../output/playwright/home-${testInfo.project.name}.png`, fullPage: true })
  await expect(page.locator('.tool-card')).toHaveCount(0)
  await page.goto('/herramientas/dkim/')
  await expect(page.getByLabel('Selector DKIM (opcional)')).toBeVisible()
  await expect(page).toHaveURL(/herramientas\/dkim/)
})

test('audit polling, evidence escapes HTML, filter, PDF link', async ({ page }) => {
  const id = '32f2bf1c-26f0-4ec7-8714-d5dc649a209c'
  const item = { id: 'dns.a', name: 'Registro A', category: 'dns', status: 'Correcto', severity: 'informativa', evidence: '<img src=x onerror=alert(1)>', explanation: 'Dirección observada.', consequences: 'Disponible.', recommendation: 'Revisa tus registros.', docs: ['https://www.rfc-editor.org/rfc/rfc1035'], weight: 1 }
  const base = { id, domain: 'example.com', tool: 'all', state: 'queued', progress: 0, findings: [], score: {}, cached: false, error: '' }
  await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'fixture-token' } }))
  await page.route('**/api/audits/?lang=*', route => route.fulfill({ status: 202, json: base }))
  await page.route(`**/api/audits/${id}/?lang=*`, route => route.fulfill({ json: { ...base, state: 'completed', progress: 100, findings: [item], score: { value: 100, coverage: 100, assessed: 1, total: 1 } } }))
  await page.goto('/')
  await page.getByLabel('¿Qué dominio quieres comprobar?').fill('example.com')
  await page.getByRole('button', { name: 'Analizar dominio' }).click()
  await expect(page.getByRole('status')).toContainText('En cola')
  await expect(page.getByRole('heading', { name: 'Resumen del análisis' })).toBeVisible({ timeout: 10000 })
  await expect(page.locator('.category-intro')).toContainText('Cómo encuentran tu web')
  await page.locator('.finding > summary').click()
  await expect(page.locator('.finding pre')).not.toBeVisible()
  await expect(page.getByText('Revisa tus registros.', { exact: true })).toBeVisible()
  await page.locator('.technical-evidence > summary').click()
  await expect(page.locator('.finding pre')).toBeVisible()
  await expect(page.locator('.finding pre')).toHaveText(item.evidence)
  await expect(page.locator('.finding img')).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Descargar PDF' })).toHaveAttribute('href', `/api/audits/${id}/pdf/?lang=es`)
  await page.getByLabel('Mostrar').selectOption('attention')
  await expect(page.getByText('No hay resultados para este filtro.')).toBeVisible()
})

test('server errors are visible and no invented results appear', async ({ page }) => {
  await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'fixture-token' } }))
  await page.route('**/api/audits/?lang=*', route => route.fulfill({ status: 429, json: { detail: 'Límite de cinco auditorías por hora alcanzado.' } }))
  await page.goto('/')
  await page.getByLabel('¿Qué dominio quieres comprobar?').fill('example.com')
  await page.getByRole('button', { name: 'Analizar dominio' }).click()
  await expect(page.getByRole('alert')).toContainText('Límite de cinco')
  await expect(page.locator('.score-panel')).toHaveCount(0)
})

test('interest is optional and shows deletion token', async ({ page }) => {
  await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'fixture-token' } }))
  await page.route('**/api/leads/', async route => {
    expect(route.request().postDataJSON().consent).toBe(true)
    await route.fulfill({ status: 201, json: { detail: 'Interés registrado.', delete_token: 'test-deletion-code-do-not-use-in-production' } })
  })
  await page.goto('/')
  await page.locator('.assistance > summary').click()
  await page.getByLabel('Tu correo').fill('test@example.com')
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Registrar mi interés' }).click()
  await expect(page.locator('.token')).toContainText('test-deletion-code')
})

test('public information and tool pages render', async ({ page }) => {
  for (const path of ['sobre-nosotros', 'privacidad', 'aviso-legal', 'codigo-abierto', 'herramientas/spf', 'herramientas/dmarc', 'herramientas/ssl', 'herramientas/dns', 'herramientas/cabeceras-http']) {
    await page.goto(`/${path}/`)
    await expect(page.locator('h1')).toBeVisible()
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex,nofollow')
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy()
  }
})

test('service paths explain scope and lead to the honest local contact state', async ({ page }) => {
  await page.route('**/api/site/', route => route.fulfill({ json: { site: null } }))
  await page.goto('/')
  await expect(page.locator('.service-grid article')).toHaveCount(3)
  await expect(page.locator('.service-limits')).toContainText('requieren autorización')
  await page.locator('.service-grid a').first().click()
  await expect(page.locator('#contacto')).toHaveAttribute('open', '')
  await expect(page.locator('#contacto summary')).toContainText('No disponible todavía')
})

test('contact includes need and optional domain in the submitted request', async ({ page }) => {
  await page.route('**/api/site/', route => route.fulfill({ json: { site: { origin: 'https://example.com', owner: 'Example', email: 'test@example.com', repository: '', offers: [], pages: {} } } }))
  await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'fixture' } }))
  await page.route('**/api/contact/', route => {
    const data = route.request().postDataJSON()
    expect(data.message).toContain('Ayuda con el correo')
    expect(data.message).toContain('example.com')
    expect(data.message).toContain('No recibo los mensajes')
    return route.fulfill({ json: { detail: 'Consulta recibida.' } })
  })
  await page.goto('/')
  await page.getByLabel('¿Qué necesitas?', { exact: true }).selectOption('Ayuda con el correo')
  await page.getByLabel('Web o dominio (opcional)').fill('example.com')
  await page.getByLabel('Correo de respuesta').fill('client@example.com')
  await page.getByLabel('¿Qué te preocupa o qué ha dejado de funcionar?').fill('No recibo los mensajes del formulario.')
  await page.locator('.contact-consent input').check()
  await page.getByRole('button', { name: 'Solicitar ayuda profesional' }).click()
  await expect(page.locator('.contact-form [role=status]')).toHaveText('Consulta recibida.')
})
