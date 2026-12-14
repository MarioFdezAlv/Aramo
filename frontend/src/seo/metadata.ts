import serviceCopy from '../service-copy.json'
import pages from './pages.json'
import { t } from '../i18n'

export const indexLanguages = ['es', 'ca', 'gl', 'eu', 'oc', 'ast', 'en', 'fr', 'pt']
export const toolPages = pages as Record<string, { name: string; description: string; checks: string[]; advice: string[]; docs: string }>
export function updateMetadata(path: string, locale: string, privateReport: boolean) {
  const entry = toolPages[path.split('/')[2]]
  const marketing = path === '/' || !!entry && path === `/herramientas/${path.split('/')[2]}/`
  if (!marketing && !privateReport) return // Informational pages retain their own translated metadata.
  const title = privateReport ? t('Informe de configuración') : entry ? `${t('Comprobar')} ${t(entry.name)}` : t(serviceCopy.title)
  const description = privateReport ? t('La nota solo refleja estas comprobaciones. Un resultado alto no garantiza que el dominio sea seguro.') : `${t(entry?.description || serviceCopy.intro)} ${t('Análisis gratuito · Sin registro')}. ${t('Informe PDF incluido')}.`
  document.title = `${title} · Aramo`
  const meta = (selector: string, content: string) => document.querySelector(selector)?.setAttribute('content', content)
  meta('meta[name="description"]', description)
  meta('meta[property="og:title"]', document.title)
  meta('meta[property="og:description"]', description)
  meta('meta[name="twitter:title"]', document.title)
  meta('meta[name="twitter:description"]', description)
  const enabled = document.querySelector('meta[name="aramo-indexable"]')?.getAttribute('content') === 'true'
  const origin = document.querySelector('meta[name="aramo-public-origin"]')?.getAttribute('content')
  meta('meta[name="robots"]', enabled && marketing && indexLanguages.includes(locale) && !privateReport ? 'index,follow,max-image-preview:large' : 'noindex,nofollow')
  if (privateReport) {
    document.querySelectorAll('link[rel="canonical"], link[rel="alternate"][hreflang]').forEach(node => node.remove())
    meta('meta[property="og:url"]', '')
  } else if (origin && marketing) {
    const url = new URL(path, origin)
    if (locale !== 'es') url.searchParams.set('lang', locale)
    const canonical = document.querySelector('link[rel="canonical"]') || document.head.appendChild(Object.assign(document.createElement('link'), { rel: 'canonical' }))
    canonical.setAttribute('href', url.href)
    meta('meta[property="og:url"]', url.href)
  }
}
