import { useServiceCopy } from './ServicePaths'
import { useEffect, useState } from 'react'
import { api } from './api'
import { t, localizedHref, useLocale } from './i18n'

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
  const [locale] = useLocale()
  const { lang: serviceLang, c } = useServiceCopy()
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const fields = new FormData(form)
    setBusy(true); setNotice('')
    try {
      const result = await api<{ detail: string }>('/api/contact/', {
        email: fields.get('email'), message: [fields.get('reason'), fields.get('domain'), fields.get('message')].filter(Boolean).join('\n'), consent: fields.get('consent') === 'on',
      })
      setNotice(result.detail); form.reset()
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'No se pudo completar la solicitud.')
    } finally { setBusy(false) }
  }
  return <section className="prose" id="contacto">
    <h2>{t('¿Necesitas ayuda con los resultados?')}</h2>
    <p>{t('El análisis y el PDF son gratuitos. Contacta para confirmar el precio y el alcance de la reparación antes de contratar.')}</p>
    {site.offers.map(offer => <article lang="es" dir="ltr" key={offer.title}><h3>{offer.title} · {offer.price}</h3><p>{offer.scope}</p></article>)}
    <form onSubmit={submit} className="contact-form" lang={locale} dir={locale === 'ar' ? 'rtl' : 'ltr'}>
      <div lang={serviceLang} dir={serviceLang === 'ar' ? 'rtl' : 'ltr'}><label htmlFor="contact-reason">{c.reason}</label><select id="contact-reason" name="reason">{c.options.map(option => <option key={option}>{option}</option>)}</select>
      <label htmlFor="contact-domain">{c.domain}</label><input id="contact-domain" name="domain" dir="ltr" maxLength={253} autoComplete="url"/></div>
      <label htmlFor="contact-email">{t('Correo de respuesta')}</label>
      <input id="contact-email" name="email" dir="ltr" type="email" autoComplete="email" required maxLength={254}/>
      <label htmlFor="contact-message" lang={serviceLang}>{c.message}</label>
      <textarea id="contact-message" name="message" required minLength={10} maxLength={1600} rows={5}
        aria-describedby="contact-hint"/>
      <p id="contact-hint">{t('Puedes incluir el enlace de tu informe. No envíes contraseñas ni claves de acceso.')}</p>
      <label className="contact-consent"><input name="consent" type="checkbox" required/>
        <span>{t('He leído la política de privacidad y acepto el tratamiento de mi consulta.')} <a href={localizedHref('/privacidad/')}>{t('política de privacidad')}</a></span></label>
      <button className="button secondary" type="submit" disabled={busy}>{busy ? t('Enviando…') : t('Solicitar ayuda profesional')}</button>
      <p role="status" aria-live="polite">{t(notice)}</p>
    </form>
    <p>{site.owner} · {site.email}</p>
  </section>
}
