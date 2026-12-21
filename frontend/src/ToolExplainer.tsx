import { t, localizedHref, useLocale } from './i18n'
import { indexLanguages, toolPages } from './seo/metadata'

export function ToolBreadcrumbs({ toolId }: { toolId: string }) {
  const [locale] = useLocale()
  const page = toolPages[toolId]
  if (!page || !indexLanguages.includes(locale)) return null
  return <nav className="breadcrumbs page-breadcrumbs" aria-label={t('Principal')} itemScope itemType="https://schema.org/BreadcrumbList">
    <span itemProp="itemListElement" itemScope itemType="https://schema.org/ListItem"><a itemProp="item" href={localizedHref('/')}><span itemProp="name">Aramo</span></a><meta itemProp="position" content="1"/></span>
    <span aria-hidden="true"> / </span>
    <span itemProp="itemListElement" itemScope itemType="https://schema.org/ListItem"><span itemProp="name">{t('Comprobar')} {t(page.name)}</span><meta itemProp="position" content="2"/></span>
  </nav>
}

export function ToolExplainer({ toolId }: { toolId: string }) {
  const [locale] = useLocale()
  const page = toolPages[toolId]
  if (!page || !indexLanguages.includes(locale)) return null
  return <section className="tool-explainer">
    <div className="explainer-grid"><article><h2>{t('Qué incluye el análisis')}</h2>{page.checks.map(text => <p key={text}>{t(text)}</p>)}</article>
    <article><h2>{t('Cómo mejorarlo')}</h2>{page.advice.map(text => <p key={text}>{t(text)}</p>)}<a href={page.docs} target="_blank" rel="noopener noreferrer">{t('Documentación oficial')}</a></article></div>
    <p>{t('La puntuación no certifica que un sistema sea seguro. No cubre autenticación, lógica de negocio, vulnerabilidades de aplicaciones ni todos los posibles fallos de infraestructura.')}</p>

  </section>
}
