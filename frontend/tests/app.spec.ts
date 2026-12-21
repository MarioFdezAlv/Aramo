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
  const summarySurface = await page.locator('.friendly-summary').evaluate(el => {
    const style = getComputedStyle(el)
    return { background: style.backgroundColor, border: style.borderTopStyle }
  })
  expect(summarySurface.background).not.toBe('rgba(0, 0, 0, 0)')
  expect(summarySurface.border).toBe('solid')
  await expect(page.locator('.summary-signals')).toBeVisible()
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
  expect(new URL(page.url()).searchParams.get('filter')).toBe('attention')
  await page.getByLabel('Mostrar').selectOption('all')
  expect(new URL(page.url()).searchParams.has('filter')).toBe(false)
})

test('server errors are visible and no invented results appear', async ({ page }) => {
  await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'fixture-token' } }))
  await page.route('**/api/audits/?lang=*', route => route.fulfill({ status: 429, json: { detail: 'Límite de cinco auditorías por hora alcanzado.' } }))
  await page.goto('/')
  await page.getByLabel('¿Qué dominio quieres comprobar?').fill('example.com')
  await page.getByRole('button', { name: 'Analizar dominio' }).click()
  await expect(page.getByRole('alert')).toContainText('Límite de cinco')
  await expect(page.locator('.score-panel')).toHaveCount(0)
  await expect(page.getByLabel('¿Qué dominio quieres comprobar?')).toBeFocused()
  await expect(page.getByLabel('¿Qué dominio quieres comprobar?')).toHaveAttribute('aria-invalid', 'true')
  await page.getByLabel('¿Qué dominio quieres comprobar?').fill('example.org')
  await expect(page.getByLabel('¿Qué dominio quieres comprobar?')).toHaveAttribute('aria-invalid', 'false')
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('open source links to the real repository and legal drafts are explicit', async ({ page }) => {
  await page.route('**/api/site/', route => route.fulfill({ json: { site: null } }))
  await page.goto('/codigo-abierto/')
  await expect(page.locator('.repository-link')).toHaveAttribute('href', 'https://github.com/MarioFdezAlv/Aramo')
  await page.goto('/privacidad/')
  await expect(page.locator('.legal-notice')).toContainText('No disponible todavía')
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
  await page.locator('input[name=consent]').check()
  await page.locator('#interest-description').fill('Me gustaría corregir el correo de mi dominio.');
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

test('public interest stores description and willingness without prices or mail', async ({ page }) => {
  await page.route('**/api/site/', route => route.fulfill({ json: { site: { origin: 'https://example.com', owner: 'Example', email: 'test@example.com', repository: '', offers: [{title:'Old',price:'999 EUR',scope:'Old'}], pages: {} } } }))
  await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'fixture' } }))
  await page.route('**/api/leads/', route => {
    const data = route.request().postDataJSON()
    expect(data.description).toContain('No recibo los mensajes')
    expect(data.willing_to_pay).toBe(true)
    expect(data.service).toBe('correo')
    return route.fulfill({status:201, json: { detail: 'Interés registrado.', delete_token:'test-delete-code' } })
  })
  await page.goto('/')
  await expect(page.locator('body')).not.toContainText('999 EUR')
  await page.locator('#contacto summary').click()
  await page.locator('#interest-service').selectOption('correo')
  await page.getByLabel('Tu correo').fill('client@example.com')
  await page.getByLabel('¿Qué te preocupa o qué ha dejado de funcionar?').fill('No recibo los mensajes del formulario.')
  await page.locator('input[name=consent]').check()
  await page.locator('input[name=willing_to_pay]').check()
  await page.getByRole('button', { name: 'Registrar mi interés' }).click()
  await expect(page.locator('.token')).toContainText('test-delete-code')
})

test('skip link transfers keyboard focus to main content', async ({ page }) => {
  await page.goto('/')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Saltar al contenido' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.locator('#main')).toBeFocused()
})

test('mobile navigation closes with Escape and after following an anchor', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile')
  await page.goto('/')
  const menu = page.getByRole('button', { name: 'Menú', exact: true })
  await menu.click()
  await expect(menu).toHaveAttribute('aria-controls', 'primary-navigation')
  await page.keyboard.press('Escape')
  await expect(menu).toHaveAttribute('aria-expanded', 'false')
  await expect(menu).toBeFocused()
  await menu.click()
  await page.getByRole('navigation', { name: 'Principal' }).getByRole('link', { name: '¿Qué necesitas resolver?' }).click()
  await expect(menu).toHaveAttribute('aria-expanded', 'false')
})

test('deletion prevents duplicate submissions and clears the token only on success', async ({ page }) => {
  await page.route('**/api/site/', route => route.fulfill({ json: { site: null } }))
  await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'fixture' } }))
  let requests = 0
  let release!: () => void
  const held = new Promise<void>(resolve => { release = resolve })
  await page.route('**/api/leads/delete/', async route => {
    requests++
    await held
    await route.fulfill({ status: 204 })
  })
  await page.goto('/privacidad/')
  const input = page.getByLabel('Código de eliminación', { exact: true })
  await input.fill('test-deletion-code-not-real')
  await page.getByRole('button', { name: 'Eliminar mis datos', exact: true }).click()
  await expect(page.locator('.delete-form')).toHaveAttribute('aria-busy', 'true')
  await expect(input).toBeDisabled()
  await page.locator('.delete-form').evaluate(form => {
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  })
  await expect.poll(() => requests).toBe(1)
  release()
  await expect(page.getByRole('status')).toHaveText('Tus datos de interés se han eliminado.')
  await expect(input).toHaveValue('')
  await expect(input).toBeEnabled()
  expect(requests).toBe(1)
})

test('description validation errors from the server are displayed', async ({ page }) => {
  await page.route('**/api/site/', route => route.fulfill({ json: { site: null } }))
  await page.route('**/api/csrf/', route => route.fulfill({ json: { csrfToken: 'fixture' } }))
  await page.route('**/api/leads/', route => route.fulfill({ status: 400, json: { description: ['Descripción no válida.'] } }))
  await page.goto('/')
  await page.locator('.assistance > summary').click()
  await page.getByLabel('Tu correo').fill('test@example.com')
  await page.locator('#interest-description').fill('Necesito ayuda con mi correo.')
  await page.locator('input[name=consent]').check()
  await page.getByRole('button', { name: 'Registrar mi interés', exact: true }).click()
  await expect(page.getByRole('alert')).toHaveText('Descripción no válida.')
  await expect(page.locator('#interest-description')).toHaveValue('Necesito ayuda con mi correo.')
})
