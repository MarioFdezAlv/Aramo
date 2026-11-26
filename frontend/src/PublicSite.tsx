import { useEffect, useState } from 'react'
import { api } from './api'
import { t } from './i18n'

export type PublicSite = {
  origin: string; owner: string; email: string; repository: string
  offers: { title: string; price: string; scope: string }[]
  pages: Record<string, string[]>
}

export function usePublicSite() {
  const [site, setSite] = useState<PublicSite | null>(null)
  const [loaded, setLoaded] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    api<{ site: PublicSite | null }>('/api/site/', undefined, controller.signal)
      .then(result => setSite(result.site)).catch(() => { /* Public build fails closed below. */ })
      .finally(() => { if (!controller.signal.aborted) setLoaded(true) })
    return () => controller.abort()
  }, [])
  return { site, loaded }
}

export function ProfessionalHelp({ site }: { site: PublicSite }) {
  return <section className="prose">
    <h2>{t('¿Necesitas ayuda con los resultados?')}</h2>
    <p>{t('El análisis y el PDF son gratuitos. Contacta para confirmar el precio y el alcance de la reparación antes de contratar.')}</p>
    {site.offers.map(offer => <article lang="es" dir="ltr" key={offer.title}><h3>{offer.title} · {offer.price}</h3><p>{offer.scope}</p></article>)}
    <a className="button secondary" href={`mailto:${site.email}`}>{t('Solicitar ayuda profesional')}</a>
    <p>{site.owner} · {site.email}</p>
  </section>
}
