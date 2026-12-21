import { useMemo } from 'react'
import { ArrowUpRight } from 'lucide-react'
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
      <h3>{title}</h3><p>{c.descriptions[i]}</p><p>{c.scopes[i]}</p><a className="text-link service-action" href="#contacto" onClick={() => { const target = document.getElementById('contacto'); if (target instanceof HTMLDetailsElement) target.open = true }}>{t("Registrar mi interés")}<ArrowUpRight size={15} aria-hidden/></a>
    </article>)}</div><p className="service-limits">{c.limits}</p>
  </section>
}
export function FriendlySummary({ findings }: { findings: { status: string }[] }) {
  const { lang, c } = useServiceCopy()
  const attention = findings.filter(f => ['Error', 'Advertencia', 'Recomendación'].includes(f.status)).length
  const unknown = findings.filter(f => f.status === 'No verificable').length
  return <section className="friendly-summary" lang={lang} dir={lang === 'ar' ? 'rtl' : 'ltr'} aria-labelledby="review-summary"><h2 id="review-summary">{c.summary}</h2>
    <div className="summary-signals"><p><strong>{attention}</strong><span>{c.attention}</span></p>
    <p><strong>{unknown}</strong><span>{c.unknown}</span></p></div>
    <div className="summary-guidance"><p>{c.note}</p><a className="button secondary" href="#contacto" onClick={() => { const target = document.getElementById('contacto'); if (target instanceof HTMLDetailsElement) target.open = true }}>{c.help}</a></div></section>
}
