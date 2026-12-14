import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { isIP } from 'node:net'

const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;')
const output = process.env.SEO_OUTPUT_DIR || 'dist'
const base = await readFile(`${output}/index.html`, 'utf8')
const assets = [...base.matchAll(/<script\b[^>]*type="module"[^>]*>[\s\S]*?<\/script>|<link\b[^>]*rel="stylesheet"[^>]*>/g)].map(match => match[0]).join('')
if (!assets.includes('type="module"')) throw new Error('Missing built application bundle')
const serviceCopy = JSON.parse(await readFile('src/service-copy.json', 'utf8'))
const tools = JSON.parse(await readFile('src/seo/pages.json', 'utf8'))
const locales = ['es', 'ca', 'gl', 'eu', 'oc', 'ast', 'en', 'fr', 'de', 'pt', 'it', 'nl', 'pl', 'ar', 'zh', 'ja', 'ko']
const indexedLocales = ['es', 'ca', 'gl', 'eu', 'oc', 'ast', 'en', 'fr', 'pt']
const publicRelease = process.env.VITE_PUBLIC_RELEASE === 'true'
const indexable = process.env.SEO_INDEXABLE === 'true'
let origin = ''
if (process.env.PUBLIC_ORIGIN) {
  const url = new URL(process.env.PUBLIC_ORIGIN)
  const host = url.hostname
  const valid = url.protocol === 'https:' && !url.username && !url.password && !url.search && !url.hash && ['/', ''].includes(url.pathname) && !url.port && !isIP(host) && !host.includes(':') && host.includes('.') && !/(^localhost$|\.(localhost|local|test|invalid|example)$)/i.test(host)
  if (valid) origin = url.origin
  else if (indexable) throw new Error('Indexing requires a real public HTTPS origin without path or credentials')
}
if (indexable && (!publicRelease || !origin)) throw new Error('SEO_INDEXABLE requires VITE_PUBLIC_RELEASE=true and a public PUBLIC_ORIGIN')
const information = {
  '/sobre-nosotros/': ['La seguridad se entiende mejor sin letra pequeña.', 'Aramo es un proyecto gratuito y de código abierto para acercar comprobaciones básicas de seguridad a particulares, autónomos y pequeñas empresas.'],
  '/privacidad/': ['Tu privacidad, con claridad.', 'Los informes contienen el dominio, su configuración pública y los resultados. Sus enlaces aleatorios caducan a los siete días y no se incluyen en buscadores. Quien tenga el enlace puede acceder al informe: no es un documento autenticado.'],
  '/aviso-legal/': ['Alcance y límites del servicio.', 'Las comprobaciones son orientativas, de bajo impacto y sobre información pública. Úsalas únicamente sobre dominios propios o para los que tengas autorización.'],
  '/codigo-abierto/': ['Abierto por diseño. Gratuito por convicción.', 'El código de esta aplicación se distribuye bajo GNU AGPLv3. El software seguirá siendo gratuito y de código abierto aunque en el futuro se ofrezcan servicios profesionales.'],
  '/auditoria/': ['Informe de configuración', 'La nota solo refleja estas comprobaciones. Un resultado alto no garantiza que el dominio sea seguro.'],
  '/404/': ['Página no encontrada.', 'Volver al inicio'],
}
const paths = ['/', ...Object.keys(tools).map(id => `/herramientas/${id}/`), ...Object.keys(information)]
const href = (path, lang) => `${path}${lang === 'es' ? '' : `?lang=${lang}`}`
const absolute = (path, lang) => `${origin}${href(path, lang)}`
const sitemap = []
const manifest = []
for (const lang of locales) {
  const dictionary = JSON.parse(await readFile(`src/locales/${lang}.json`, 'utf8'))
  const t = value => dictionary[value] || value
  const p = value => `<p>${escape(t(value))}</p>`
  const nav = Object.entries(tools).map(([id, tool]) => `<a href="${href(`/herramientas/${id}/`, lang)}">${escape(t('Comprobar'))} ${escape(t(tool.name))}</a>`).join(' · ')
  for (const path of paths) {
    const id = path.split('/')[2]
    const tool = tools[id]
    const marketing = path === '/' || !!tool
    const eligible = marketing && indexedLocales.includes(lang)
    const allowed = indexable && eligible
    const title = information[path] ? t(information[path][0]) : tool ? `${t('Comprobar')} ${t(tool.name)}` : t(serviceCopy.title)
    const description = information[path] ? t(information[path][1]) : `${t(tool?.description || serviceCopy.intro)} ${t('Análisis gratuito · Sin registro')}. ${t('Informe PDF incluido')}.`
    let content = `<h1 itemprop="name">${escape(title)}</h1><p itemprop="description">${escape(description)}</p>`
    if (tool && indexedLocales.includes(lang)) {
      content += `<nav aria-label="${escape(t('Principal'))}" itemscope itemtype="https://schema.org/BreadcrumbList"><span itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem"><a itemprop="item" href="${href('/', lang)}"><span itemprop="name">Aramo</span></a><meta itemprop="position" content="1"></span> / <span itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem"><span itemprop="name">${escape(title)}</span><meta itemprop="position" content="2"></span></nav>`
      content += `<section><h2>${escape(t('Qué incluye el análisis'))}</h2>${tool.checks.map(p).join('')}</section>`
      content += `<section><h2>${escape(t('Cómo mejorarlo'))}</h2>${tool.advice.map(p).join('')}<a href="${tool.docs}">${escape(t('Documentación oficial'))}</a></section>`
    } else if (path === '/') {
      content += `<section><h2>${escape(t(serviceCopy.heading))}</h2>${serviceCopy.titles.map((title, index) => `<article><h3>${escape(t(title))}</h3>${p(serviceCopy.descriptions[index])}${p(serviceCopy.scopes[index])}</article>`).join('')}${p(serviceCopy.limits)}</section>`


      content += `<section><h2>${escape(t('Entiende primero. Decide después.'))}</h2>${p('La auditoría es gratuita. Tú eliges cómo resolver lo que encuentres.')}${p('Consultas DNS, políticas de correo, certificado TLS y cabeceras HTTP. El informe incluye evidencias, recomendaciones y una copia en PDF.')}</section>`
    }
    if (marketing) content += p('La puntuación no certifica que un sistema sea seguro. No cubre autenticación, lógica de negocio, vulnerabilidades de aplicaciones ni todos los posibles fallos de infraestructura.')
    // Avoid announcing a private report, a draft legal page or a nonexistent route as canonical content.
    const canonical = origin && marketing ? `<link rel="canonical" href="${escape(absolute(path, lang))}">` : ''
    // Google documents ISO 639-1 hreflang values; ast has no two-letter equivalent.
    // Asturian remains crawlable and in the sitemap, with lang=ast and ordinary language links.
    const alternates = origin && eligible ? indexedLocales.filter(code => code.length === 2).map(code => `<link rel="alternate" hreflang="${code}" href="${escape(absolute(path, code))}">`).join('') + `<link rel="alternate" hreflang="x-default" href="${escape(absolute(path, 'es'))}">` : ''
    const social = `<meta property="og:type" content="website"><meta property="og:site_name" content="Aramo"><meta property="og:title" content="${escape(title)} · Aramo"><meta property="og:description" content="${escape(description)}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="${escape(title)} · Aramo"><meta name="twitter:description" content="${escape(description)}">` + (origin && marketing ? `<meta property="og:url" content="${escape(absolute(path, lang))}"><meta property="og:image" content="${origin}/social/aramo.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="Aramo · DNS · SPF · DKIM · DMARC · TLS · HTTP"><meta name="twitter:image" content="${origin}/social/aramo.png">` : '')
    const html = `<!doctype html><html lang="${lang === 'oc' ? 'oc-ES-aranes' : lang === 'zh' ? 'zh-Hans' : lang}" dir="${lang === 'ar' ? 'rtl' : 'ltr'}" data-theme="dark"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${escape(title)} · Aramo</title><meta name="description" content="${escape(description)}"><meta name="robots" content="${allowed ? 'index,follow,max-image-preview:large' : 'noindex,nofollow'}"><meta name="aramo-indexable" content="${indexable}"><meta name="aramo-public-origin" content="${escape(origin)}"><meta name="color-scheme" content="dark"><link rel="icon" type="image/svg+xml" href="/favicon.svg"><link rel="preload" href="/fonts/InterVariable.woff2" as="font" type="font/woff2" crossorigin>${canonical}${alternates}${social}${assets}</head><body><div id="root"><header class="header"><a class="brand" href="${href('/', lang)}">Aramo<span class="brand-origin" lang="ast">fecho n’Asturies</span></a></header><main id="main" itemscope itemtype="https://schema.org/WebPage">${content}${marketing ? `<nav aria-label="Languages">${indexedLocales.map(code => `<a href="${href(path, code)}" lang="${code}">${code}</a>`).join(' · ')}</nav>` : ''}</main><footer><span>Aramo · AGPLv3</span><nav><a href="${href('/privacidad/', lang)}">${escape(t('Privacidad'))}</a> · <a href="${href('/aviso-legal/', lang)}">${escape(t('Aviso legal'))}</a></nav></footer></div></body></html>`
    const directory = `${output}${path}`
    await mkdir(directory, { recursive: true })
    await writeFile(`${directory}index.${lang}.html`, html)
    if (lang === 'es') await writeFile(`${directory}index.html`, html)
    if (path === '/404/' && lang === 'es') await writeFile(`${output}/404.html`, html)
    if (allowed) sitemap.push(absolute(path, lang))
    manifest.push({ path, lang, indexable: allowed, file: `${path}index.${lang}.html` })
  }
}
await writeFile(`${output}/robots.txt`, indexable ? `User-agent: *\nAllow: /\nDisallow: /admin/\nSitemap: ${origin}/sitemap.xml\n` : 'User-agent: *\nDisallow: /\n')
await writeFile(`${output}/sitemap.xml`, `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${sitemap.map(url => `<url><loc>${escape(url)}</loc></url>`).join('')}</urlset>\n`)
await writeFile(`${output}/seo-manifest.json`, JSON.stringify({ indexable, origin, pages: manifest }, null, 2))
console.log(`SEO: ${manifest.length} static pages; ${sitemap.length} indexable URLs; private reports excluded.`)
