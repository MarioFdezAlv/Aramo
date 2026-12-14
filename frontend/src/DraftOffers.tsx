import { useEffect, useState } from 'react'
import { api } from './api'
import { useLocale } from './i18n'

type Catalogue = {
  language: string; title: string; notice: string; terms: string
  offers: { id: string; title: string; price: string; scope: string }[]
}
export function DraftOffers() {
  const [locale] = useLocale()
  const [catalogue, setCatalogue] = useState<Catalogue | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    setCatalogue(null)
    api<Catalogue>(`/api/offers/?lang=${locale}`, undefined, controller.signal)
      .then(setCatalogue).catch(() => { /* Never invent prices if the source is unavailable. */ })
    return () => controller.abort()
  }, [locale])
  if (!catalogue) return null
  return <section className="draft-offers" lang={catalogue.language} dir="ltr">
    <h2>{catalogue.title}</h2><p>{catalogue.notice}</p>
    <div className="offer-grid">{catalogue.offers.map(offer => <article key={offer.id}>
      <h3>{offer.title}</h3><strong className="offer-price">{offer.price}</strong><p>{offer.scope}</p>
    </article>)}</div><p>{catalogue.terms}</p>
  </section>
}
