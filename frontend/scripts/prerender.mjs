import { readFile, writeFile, mkdir } from 'node:fs/promises'
const html = await readFile('dist/index.html', 'utf8')
const pages = {
  'sobre-nosotros': ['Sobre el proyecto', 'Plataforma gratuita y abierta de comprobaciones de seguridad de dominios.'],
  'privacidad': ['Privacidad', 'Información sobre informes, conservación, datos de interés y eliminación. Borrador local.'],
  'aviso-legal': ['Aviso legal', 'Alcance de las comprobaciones y límites del servicio. Borrador local.'],
  'codigo-abierto': ['Código abierto', 'AGPLv3. Metodología transparente y puntuación orientativa, no una garantía de seguridad.'],
  'herramientas/dns': ['Comprobar DNS', 'Revisa registros A, AAAA, MX, NS, TXT y el estado de DNSSEC.'],
  'herramientas/spf': ['Comprobar SPF', 'Revisa políticas SPF, registros múltiples, includes y límites de consultas.'],
  'herramientas/dmarc': ['Comprobar DMARC', 'Consulta la política DMARC y su configuración básica.'],
  'herramientas/dkim': ['Comprobar DKIM', 'Valida la clave pública de un selector DKIM conocido.'],
  'herramientas/ssl': ['Comprobar SSL y TLS', 'Consulta certificado, confianza, caducidad y protocolos TLS.'],
  'herramientas/cabeceras-http': ['Comprobar cabeceras HTTP', 'Revisa cabeceras de seguridad con explicaciones y contexto.'],
  'auditoria': ['Informe de auditoría', 'Informe privado por enlace. No debe indexarse.'],
}
for (const [path, [title, description]] of Object.entries(pages)) {
  await mkdir(`dist/${path}`, { recursive: true })
  const page = html.replace(/<title>.*?<\/title>/, `<title>${title} · Aramo</title>`)
    .replace(/<meta name="description" content="[^"]*"\s*\/>/, `<meta name="description" content="${description}"/>`)
    .replace(/<div id="root">.*?<\/div>/s, `<div id="root"><main><h1>${title}</h1><p>${description}</p><a href="/">Inicio</a></main></div>`)
  await writeFile(`dist/${path}/index.html`, page)
}
// Phase 1 is private: all pages stay noindex. No invented public origin in a sitemap.
await writeFile('dist/robots.txt', 'User-agent: *\nDisallow: /\n')
const origin = new URL(process.env.PUBLIC_ORIGIN || 'http://localhost:8090').origin
if (!/^https?:\/\//.test(origin)) throw new Error('PUBLIC_ORIGIN debe ser HTTP(S)')
const paths = ['', ...Object.keys(pages).filter(p => p !== 'auditoria')]
const xmlEscape = s => s.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('"', '&quot;')
await writeFile('dist/sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + paths.map(p => `<url><loc>${xmlEscape(origin)}/${p ? p + '/' : ''}</loc></url>`).join('') + '</urlset>\n')
