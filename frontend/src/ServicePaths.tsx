import { useMemo } from 'react'
import { t, useLocale } from './i18n'
import base from './service-copy.json'

export function useServiceCopy() {
  const [lang] = useLocale()
  const c = useMemo(() => Object.fromEntries(Object.entries(base).map(([key, value]) =>
    [key, Array.isArray(value) ? value.map(t) : t(value)])) as typeof base, [lang])
  return { lang, c }
}
export function ServicePaths() {
  const { lang, c } = useServiceCopy()
  return <section id="servicios" className="service-paths" lang={lang} dir={lang === 'ar' ? 'rtl' : 'ltr'} aria-labelledby="services-heading">
    <h2 id="services-heading">{c.heading}</h2><p>{t("Estamos valorando ofrecer ayuda profesional. Todavía no está disponible. Puedes dejar tu interés, sin compromiso ni contratación.")}</p><div className="service-grid">{c.titles.map((title, i) => <article key={title}>
      <h3>{title}</h3><p>{c.descriptions[i]}</p><p>{c.scopes[i]}</p><a className="button secondary" href="#contacto" onClick={() => { const target = document.getElementById('contacto'); if (target instanceof HTMLDetailsElement) target.open = true }}>{t("Registrar mi interés")}</a>
    </article>)}</div><p className="service-limits">{c.limits}</p>
  </section>
}
export function FriendlySummary({ findings }: { findings: { status: string }[] }) {
  const { lang, c } = useServiceCopy()
  return <section className="friendly-summary" lang={lang} dir={lang === 'ar' ? 'rtl' : 'ltr'}><h2>{c.summary}</h2>
    <p><strong>{findings.filter(f => ['Error', 'Advertencia', 'Recomendación'].includes(f.status)).length}</strong> · {c.attention}</p>
    <p><strong>{findings.filter(f => f.status === 'No verificable').length}</strong> · {c.unknown}</p>
    <p>{c.note}</p><a className="button secondary" href="#contacto" onClick={() => { const target = document.getElementById('contacto'); if (target instanceof HTMLDetailsElement) target.open = true }}>{c.help}</a></section>
}
