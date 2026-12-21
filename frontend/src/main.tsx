import { ServicePaths, FriendlySummary, useServiceCopy } from './ServicePaths'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowRight, ArrowUpRight, ChevronDown, Download, Globe2, LockKeyhole,
  Mail, Menu, ShieldCheck, X } from 'lucide-react'
import { api, type Audit, type Finding } from './api'
import { t, useLocale, initializeLocale, localizedHref } from './i18n'
import './styles.css'
import './presentation.css'
import { LanguagePicker } from './LanguagePicker'
import { ToolExplainer, ToolBreadcrumbs } from './ToolExplainer'
import { updateMetadata } from './seo/metadata'
import { plainCategory } from './plain-language'
import { usePublicSite } from './PublicSite'

const tools = [
  { id: 'dns', title: 'DNS', text: 'Registros, servidores y DNSSEC.', icon: Globe2 },
  { id: 'spf', title: 'SPF', text: 'Servidores autorizados para enviar correo.', icon: Mail },
  { id: 'dmarc', title: 'DMARC', text: 'Política de autenticación del correo.', icon: ShieldCheck },
  { id: 'dkim', title: 'DKIM', text: 'Clave pública del selector de correo.', icon: Mail },
  { id: 'ssl', title: 'SSL / TLS', text: 'Certificado, caducidad y protocolos.', icon: LockKeyhole },
  { id: 'cabeceras-http', title: 'Cabeceras HTTP', text: 'Cabeceras de seguridad del servidor.', icon: ShieldCheck },
]
const categories: Record<string, string> = { dns: 'DNS y resolución', email: 'Seguridad del correo', tls: 'Certificado y TLS', http: 'Web y cabeceras' }
const tones: Record<string, string> = { Correcto: 'good', Recomendación: 'tip', Advertencia: 'warning', Error: 'bad', 'No verificable': 'unknown', 'No aplicable': 'unknown' }
const info: Record<string, { title: string; paragraphs: string[]; notice?: string }> = {
  '/sobre-nosotros/': { title: 'La seguridad se entiende mejor sin letra pequeña.', paragraphs: [
    'Aramo es un proyecto gratuito y de código abierto para acercar comprobaciones básicas de seguridad a particulares, autónomos y pequeñas empresas.',
    'Consultamos información pública de DNS, certificados, correo y respuestas HTTP. No explotamos vulnerabilidades, no hacemos fuerza bruta y no modificamos los sistemas analizados.',
    'Estamos valorando ofrecer ayuda profesional. Todavía no está disponible. Puedes dejar tu interés, sin compromiso ni contratación.' ] },
  '/privacidad/': { title: 'Tu privacidad, con claridad.', notice: 'Borrador para desarrollo local. Antes de un lanzamiento público deberán identificarse el responsable, el contacto de privacidad y las bases legales aplicables.', paragraphs: [
    'Los informes contienen el dominio, su configuración pública y los resultados. Sus enlaces aleatorios caducan a los siete días y no se incluyen en buscadores. Quien tenga el enlace puede acceder al informe: no es un documento autenticado.',
    'Para limitar el abuso se usan identificadores temporales derivados de la IP mediante HMAC, no la IP en claro. Las consultas DNS se realizan mediante Cloudflare y los servidores analizados ven la IP del escáner.',
    'El formulario opcional guarda correo, servicio de interés, fecha y versión de consentimiento. Conserva el código de eliminación que recibirás. Retención prevista: 90 días, mediante la herramienta de limpieza manual; la limpieza automática no está activada en esta fase.',
    'Solo se usan cookies técnicas de CSRF y, para administradores, de sesión. La preferencia de tema se guarda en tu navegador. No hay seguimiento publicitario. Las estadísticas son agregadas. El idioma elegido también se guarda en tu navegador.' ] },
  '/aviso-legal/': { title: 'Alcance y límites del servicio.', notice: 'Borrador para una instalación local. Titular y datos de contacto pendientes antes de cualquier publicación. Este texto no sustituye la revisión legal necesaria para un servicio público.', paragraphs: [
    'Las comprobaciones son orientativas, de bajo impacto y sobre información pública. Úsalas únicamente sobre dominios propios o para los que tengas autorización.',
    'La puntuación no certifica que un sistema sea seguro. No cubre autenticación, lógica de negocio, vulnerabilidades de aplicaciones ni todos los posibles fallos de infraestructura.' ] },
  '/codigo-abierto/': { title: 'Abierto por diseño. Gratuito por convicción.', paragraphs: [
    'El código de esta aplicación se distribuye bajo GNU AGPLv3. El software seguirá siendo gratuito y de código abierto aunque en el futuro se ofrezcan servicios profesionales.',
    'Puntuación v1.0: cada prueba tiene un peso de 1 a 3. Correcto aporta 100% de su peso; Recomendación 80%; Advertencia 40%; Error 0%. El resultado es la media ponderada sobre las pruebas evaluables.',
    'No verificable y No aplicable no penalizan. La cobertura muestra qué proporción del peso previsto pudo evaluarse, excluyendo lo no aplicable. Si no hay pruebas evaluables no se asigna nota. No compares informes con distinta cobertura como si fueran equivalentes.' ] },
}

function FindingCard({ item, language }: { item: Finding; language: string }) {
  return <details className="finding"><summary><span className={`dot ${tones[item.status]}`} />
    <span className="finding-title"><span lang={language}>{item.name}</span><small>{t("Gravedad:")} {t(item.severity)}</small></span>
    <span className={`status ${tones[item.status]}`}>{t(item.status)}</span><ChevronDown size={17} aria-hidden /></summary>
    <div className="finding-content"><p lang={language} dir="ltr">{item.explanation}</p>
      <h4>{t("Qué puede suponer")}</h4><p lang={language} dir="ltr">{item.consequences}</p><h4>{t("Cómo mejorarlo")}</h4><p lang={language} dir="ltr">{item.recommendation}</p>
      <details className="technical-evidence"><summary>{t("Evidencia técnica")}</summary><pre dir="ltr">{item.evidence}</pre>
      <div className="references">{item.docs.map((url, i) => <a key={url} href={url} target="_blank" rel="noopener noreferrer">{t("Documentación oficial")}{item.docs.length > 1 ? i + 1 : ''}<ArrowUpRight size={14}/></a>)}</div>
      <small>{t("Peso en la puntuación:")} {item.weight}</small></details></div></details>
}

function Interest() {
  const [locale] = useLocale()
  const [message, setMessage] = useState(''), [token, setToken] = useState(''), [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  const pending = useRef(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (pending.current || token) return
    pending.current = true
    setBusy(true); setMessage(''); setFailed(false)
    const form = new FormData(e.currentTarget)
    try { const result = await api<{ detail: string; delete_token: string }>('/api/leads/', { email: form.get('email'), service: form.get('service'), description: form.get('description'), willing_to_pay: form.get('willing_to_pay') === 'on', consent: form.get('consent') === 'on' }); setMessage("Interés registrado."); setToken(result.delete_token) }
    catch (err) { setFailed(true); setMessage(err instanceof Error ? err.message : t("No se pudo enviar.")) } finally { pending.current = false; setBusy(false) }
  }
  return <section className="interest" lang={locale} dir={locale === 'ar' ? 'rtl' : 'ltr'}><div><span className="eyebrow">{t("Asistencia profesional · Próximamente")}</span><h2>{t("¿Necesitas ayuda con los resultados?")}</h2>
    <p>{t("Estamos valorando ofrecer ayuda profesional. Todavía no está disponible. Puedes dejar tu interés, sin compromiso ni contratación.")}</p></div>
    <form onSubmit={submit} aria-busy={busy}><label htmlFor="interest-email">{t("Tu correo")}</label><input id="interest-email" name="email" type="email" required spellCheck={false} autoComplete="email" maxLength={254} placeholder={t("tu@dominio.es")}/>
      <label htmlFor="interest-service">{t("¿Dónde necesitas ayuda?")}</label><select id="interest-service" name="service"><option value="integral">{t("Seguridad del dominio")}</option><option value="correo">{t("Correo electrónico")}</option><option value="spf">{t("SPF")}</option><option value="dkim">{t("DKIM")}</option><option value="dmarc">{t("DMARC")}</option><option value="tls">{t("Certificados TLS")}</option><option value="dns">{t("DNS")}</option><option value="cabeceras">{t("Cabeceras HTTP")}</option></select>
      <label htmlFor="interest-description">{t("¿Qué te preocupa o qué ha dejado de funcionar?")}</label><textarea id="interest-description" name="description" required minLength={10} maxLength={2000} rows={5}/>
      <p>{t('Puedes incluir el enlace de tu informe. No envíes contraseñas ni claves de acceso.')}</p>
      <label className="checkbox"><input type="checkbox" name="willing_to_pay"/><span>{t("Me interesaría pagar por resolverlo, sin compromiso.")}</span></label>
      <p>{t("Datos del formulario: finalidad y acceso.")}</p>
      <label className="checkbox"><input type="checkbox" name="consent" required/><span>{t("Acepto el tratamiento de mi correo para registrar este interés según la")} <a href={localizedHref("/privacidad/")}>{t("política de privacidad")}</a>.</span></label>
      <button className="button secondary" disabled={busy || !!token}>{busy ? t("Guardando…") : t("Registrar mi interés")}<ArrowRight size={16}/></button>
      {message && <p id="interest-message" className={failed ? 'field-error' : undefined} role={failed ? 'alert' : 'status'}>{t(message)}</p>}{token && <div className="token"><strong>{t("Tu código de eliminación")}</strong><code>{token}</code><p>{t("Guárdalo: no volverá a mostrarse.")}</p></div>}</form></section>
}

function DeleteInterest() {
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  const pending = useRef(false)
  const input = useRef<HTMLInputElement>(null)
  async function remove(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (pending.current) return
    const form = e.currentTarget
    const data = new FormData(form)
    pending.current = true
    setBusy(true)
    setMessage(''); setFailed(false)
    try {
      await api('/api/leads/delete/', { token: data.get('token') })
      form.reset()
      setMessage("Tus datos de interés se han eliminado.")
    } catch (err) {
      setFailed(true); setMessage(err instanceof Error ? err.message : "No se pudo eliminar."); input.current?.focus()
    } finally {
      pending.current = false
      setBusy(false)
    }
  }
  return <form className="delete-form" onSubmit={remove} aria-busy={busy}><h2>{t("Eliminar mi solicitud de interés")}</h2><label htmlFor="delete-code">{t("Código de eliminación")}</label><input ref={input} name="token" id="delete-code" required minLength={20} maxLength={128} disabled={busy} autoComplete="off" autoCapitalize="none" spellCheck={false} aria-invalid={failed} aria-describedby="delete-message"/><button className="button secondary" disabled={busy}>{t("Eliminar mis datos")}</button><p id="delete-message" className={failed ? 'field-error' : undefined} role={failed ? 'alert' : 'status'}>{t(message)}</p></form>
}

function App() {
  const { lang: serviceLang, c: serviceCopy } = useServiceCopy()
  const { site, loaded } = usePublicSite()
  const [locale, changeLocale] = useLocale()
  const path = window.location.pathname.replace(/\/?$/, '/')
  const tool = tools.find(t => path === `/herramientas/${t.id}/`)
  const [dkimOpen, setDkimOpen] = useState(tool?.id === 'dkim')
  const dkimPanel = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!dkimOpen) return
    const outside = (event: PointerEvent) => {
      if (!dkimPanel.current?.contains(event.target as Node)) setDkimOpen(false)
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [dkimOpen])
  const information = info[path]
  const repository = site?.repository ?? 'https://github.com/MarioFdezAlv/Aramo'
  const [menu, setMenu] = useState(false), [domain, setDomain] = useState(''), [selector, setSelector] = useState('')
  const [audit, setAudit] = useState<Audit | null>(null), [error, setError] = useState(''), [submitting, setSubmitting] = useState(false)
  const [filter, setFilter] = useState(() => {
    const value = new URLSearchParams(window.location.search).get('filter')
    return value === 'attention' || value === 'unknown' ? value : 'all'
  })
  const menuButton = useRef<HTMLButtonElement>(null)
  const domainInput = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (!menu) return
    const dismiss = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMenu(false)
        menuButton.current?.focus()
      }
    }
    document.addEventListener('keydown', dismiss)
    return () => document.removeEventListener('keydown', dismiss)
  }, [menu])
  const busy = submitting || !!audit && ['queued', 'running'].includes(audit.state)
  useEffect(() => {
    if (error && !audit && !submitting) domainInput.current?.focus()
  }, [error, audit, submitting])
  function changeFilter(value: string) {
    setFilter(value)
    const url = new URL(window.location.href)
    if (value === 'all') url.searchParams.delete('filter')
    else url.searchParams.set('filter', value)
    window.history.replaceState(null, '', url)
  }
  useEffect(() => {
    if (information) {
      document.title = `${t(information.title)} · Aramo`
      document.querySelector('meta[name="description"]')?.setAttribute('content', t(information.paragraphs[0]))
    }
    updateMetadata(path, locale, !!audit || path === '/auditoria/')
  }, [information, path, locale, audit])
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('id')
    if (!id) return
    if (!/^[a-f0-9-]{36}$/.test(id)) { setError(t("Identificador de informe no válido.")); return }
    const controller = new AbortController()
    api<Audit>(`/api/audits/${id}/?lang=${locale}`, undefined, controller.signal).then(setAudit).catch(e => { if (!controller.signal.aborted) setError(e.message) })
    return () => controller.abort()
  }, [locale])
  useEffect(() => {
    if (!audit || !['queued', 'running'].includes(audit.state)) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      api<Audit>(`/api/audits/${audit.id}/?lang=${locale}`, undefined, controller.signal).then(setAudit)
        .catch(e => { if (!controller.signal.aborted) { setError(e.message); setAudit({ ...audit, state: 'polling-error' }) } })
    }, 2500)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [audit, locale])
  async function submit(e: FormEvent) {
    e.preventDefault(); setError(''); setSubmitting(true); setAudit(null)
    try { const result = await api<Audit>(`/api/audits/?lang=${locale}`, { domain, selector, tool: 'all' }); setAudit(result); window.history.replaceState(null, '', `/auditoria/?id=${result.id}&lang=${locale}`) }
    catch (err) { setError(err instanceof Error ? err.message : t("No se pudo iniciar la auditoría.")) }
    finally { setSubmitting(false) }
  }
  const unknownPath = !tool && !information && !['/', '/auditoria/'].includes(path)
  if (import.meta.env.VITE_PUBLIC_RELEASE === 'true' && !site) return <main className="prose" role="status"><h1>Aramo</h1><p>{loaded ? t('No se pudo conectar al servidor. Inténtalo más tarde.') : t('Iniciando…')}</p></main>
  return <><a className="skip" href="#main">{t("Saltar al contenido")}</a><header className="header"><a href={localizedHref("/")} className="brand" translate="no" aria-label={t("Aramo, inicio")}><span>{t("Aramo")}</span><span className="brand-origin" lang="ast" dir="ltr">fecho n’Asturies</span></a>
    <nav id="primary-navigation" onClick={event => { if ((event.target as Element).closest("a")) setMenu(false) }} aria-label={t("Principal")} className={menu ? 'nav open' : 'nav'}><a href={localizedHref("/#servicios")}>{t("¿Qué necesitas resolver?")}</a><a href={localizedHref("/sobre-nosotros/")}>{t("El proyecto")}</a><a href={localizedHref("/codigo-abierto/")}>{t("Código abierto")}<ArrowUpRight size={14}/></a></nav>
    <div className="header-actions"><LanguagePicker locale={locale} onChange={changeLocale}/><button ref={menuButton} type="button" aria-controls="primary-navigation" className="icon-button mobile-menu" aria-label={t("Menú")} aria-expanded={menu} onClick={() => setMenu(!menu)}>{menu ? <X/> : <Menu/>}</button></div></header>
    <main id="main" tabIndex={-1} itemScope itemType="https://schema.org/WebPage">
      {unknownPath ? <section className="prose"><h1>{t("Página no encontrada.")}</h1><a href={localizedHref("/")}>{t("Volver al inicio")}</a></section> : information ? <section className="prose"><span className="eyebrow">{t("Aramo · El proyecto")}</span><h1>{t(information.title)}</h1>{information.notice && !site && <aside className="legal-notice"><strong>{t("No disponible todavía")}</strong><p>{t(information.notice)}</p></aside>}{site ? site.pages[path.replaceAll('/', '')]?.map(p => <p lang="es" dir="ltr" key={p}>{p}</p>) : information.paragraphs.map(p => <p key={p}>{t(p)}</p>)}{path === '/codigo-abierto/' && <a className="repository-link" href={repository} target="_blank" rel="noopener noreferrer">{t("Código abierto")}<ArrowUpRight size={16} aria-hidden/></a>}{path === '/privacidad/' && <DeleteInterest/>}</section> : <>
      {!audit && tool && <ToolBreadcrumbs toolId={tool.id}/>}
      {!audit && <section className="hero"><div className="hero-main"><p className="release">{t("Seguridad que puedes entender")}</p><h1 itemProp="name" lang={tool ? undefined : serviceLang}>{tool ? `${t("Comprobar")} ${t(tool.title)}` : serviceCopy.title}</h1><p className="hero-description" itemProp="description" lang={tool ? undefined : serviceLang}>{tool ? t(tool.text) : t("Descubre qué está bien, qué necesita atención y cómo mejorar la seguridad de tu web y tu correo.")}</p><p className="hero-caption"><ShieldCheck size={17} aria-hidden/>{t("Análisis gratuito · Sin registro")}</p><a className="hero-link" href="#como-funciona">{t("Qué encontrarás en tu informe")}<ArrowRight size={16} aria-hidden/></a></div><div className="analysis-workspace">
        <div className="workspace-heading"><Globe2 size={20}/><span>{t("Tu dominio, bajo la lupa")}</span><span className="free-tag">{t("Gratis")}</span></div>
        <form onSubmit={submit} className="audit-form" aria-busy={submitting}><label htmlFor="domain">{t("¿Qué dominio quieres comprobar?")}</label><div className="domain-field"><input ref={domainInput} dir="ltr" id="domain" name="domain" aria-invalid={!!error && !audit} aria-describedby={error && !audit ? 'domain-note domain-error' : 'domain-note'} value={domain} onChange={e => { setDomain(e.target.value); if (error) setError('') }} placeholder={t("tudominio.es")} required maxLength={253} autoComplete="off" autoCapitalize="none" spellCheck={false} disabled={busy}/><button className="button primary" disabled={busy}>{submitting ? t("Iniciando…") : t("Analizar dominio")}<ArrowRight size={16} aria-hidden/></button></div>
          {error && !audit && <div className="notice error field-error" id="domain-error" role="alert">{t(error)}</div>}
          <div className="advanced" ref={dkimPanel} onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setDkimOpen(false) }} onKeyDown={e => { if (e.key === 'Escape' && dkimOpen) { e.preventDefault(); setDkimOpen(false); dkimPanel.current?.querySelector('button')?.focus() } }}><button type="button" className="advanced-toggle" aria-expanded={dkimOpen} aria-controls="dkim-fields" onClick={() => setDkimOpen(open => !open)}>{t("¿Tienes un selector DKIM?")}<ChevronDown size={14} aria-hidden/></button><div id="dkim-fields" className={dkimOpen ? 'advanced-fields' : 'advanced-fields is-collapsed'} aria-hidden={!dkimOpen} inert={!dkimOpen}><label htmlFor="selector">{t("Selector DKIM (opcional)")}</label><input dir="ltr" id="selector" name="selector" autoComplete="off" autoCapitalize="none" spellCheck={false} value={selector} onChange={e => setSelector(e.target.value)} placeholder={t("Ejemplo: selector1")} maxLength={100}/><small>{t("Sin selector, DKIM se mostrará como «No verificable».")}</small></div></div>
          <p className="form-note" id="domain-note">{t("Utiliza un dominio propio o autorizado.")}</p><div className="workspace-foot"><Download size={15} aria-hidden/><span>{t("Informe PDF incluido")}</span><span>{t("DNS · Correo · TLS · HTTP")}</span></div></form>
        <details className="scope"><summary>{t("Qué incluye el análisis")}</summary><p>{t("Consultas DNS, políticas de correo, certificado TLS y cabeceras HTTP. El informe incluye evidencias, recomendaciones y una copia en PDF.")}</p><p>{t("No se realizan ataques ni se modifica el dominio. Los resultados reflejan solo las comprobaciones realizadas, no garantizan la seguridad del sistema.")}</p></details></div></section>}
      {error && audit && <div className="notice error" role="alert">{t(error)} {audit.state === 'polling-error' && <button onClick={() => window.location.reload()}>{t("Reintentar consulta")}</button>}</div>}
      {audit && <section className="results">{!["es", "ca", "gl", "eu", "ast", "oc", "en", "fr", "pt"].includes(locale) && <p className="translation-note" lang={locale}>{t("Los resultados web se muestran en español; el PDF se descargará en inglés.")}</p>}<a href={localizedHref("/")} className="back">{t("← Analizar otro dominio")}</a><div className="results-heading"><div><span className="eyebrow">{t("Informe de configuración")}</span><h1 dir="ltr">{audit.domain}</h1><p>{audit.cached ? t("Resultado reciente reutilizado (máximo 15 minutos).") : t("Comprobaciones de bajo impacto sobre información pública.")}</p></div>{audit.state === 'completed' && <a className="button secondary" href={`/api/audits/${audit.id}/pdf/?lang=${locale}`}><Download size={17}/>{t("Descargar PDF")}</a>}</div>
        {['queued', 'running'].includes(audit.state) && <div className="progress-panel" role="status" aria-live="polite"><strong>{audit.state === 'queued' ? t("En cola. Tu auditoría está preparada.") : t("Comprobando la configuración…")}</strong><progress max={100} value={audit.progress} aria-label={t("Progreso de auditoría")}/><p>{audit.progress}{t("% · El progreso avanza cuando termina cada categoría. Una auditoría completa puede tardar varios minutos.")}</p></div>}
        {audit.state === 'failed' && <div className="notice error" role="alert">{t(audit.error)} <a href={localizedHref("/")}>{t("Volver a intentarlo")}</a></div>}
        {audit.state === 'completed' && <FriendlySummary findings={audit.findings}/>}
        {audit.state === 'completed' && <div className="score-panel"><div className="score-number">{audit.score.value ?? '—'}<span>/100</span></div><div><h2>{t("Resumen del análisis")}</h2><p>{t("Cobertura:")} <strong>{audit.score.coverage}%</strong> · {audit.score.assessed} {t("comprobaciones evaluables de")} {audit.score.total}.</p><p>{t("La nota solo refleja estas comprobaciones. Un resultado alto no garantiza que el dominio sea seguro.")}</p><a href={localizedHref("/codigo-abierto/")}>{t("Cómo calculamos la puntuación")}<ArrowUpRight size={14}/></a></div></div>}
        {audit.findings.length > 0 && <><div className="filter-row"><h2>{t("Resultados por categoría")}</h2><label>{t("Mostrar")}<select name="finding-filter" value={filter} onChange={e => changeFilter(e.target.value)}><option value="all">{t("Todos los resultados")}</option><option value="attention">{t("Recomendaciones y problemas")}</option><option value="unknown">{t("No verificables")}</option></select></label></div>
          {Object.entries(categories).map(([key, title]) => { const items = audit.findings.filter(f => f.category === key && (filter === 'all' || filter === 'unknown' && f.status === 'No verificable' || filter === 'attention' && ['Recomendación', 'Advertencia', 'Error'].includes(f.status))); return items.length > 0 && <section className="category" key={key}><h3>{t(title)}<span>{items.length}</span></h3><p className="category-intro" lang={plainCategory(key, locale).lang}>{plainCategory(key, locale).text}</p>{items.map(f => <FindingCard key={f.id} item={f} language={audit.language || "es"}/>)}</section> })}
          {!audit.findings.some(f => filter === 'all' || filter === 'unknown' && f.status === 'No verificable' || filter === 'attention' && ['Recomendación', 'Advertencia', 'Error'].includes(f.status)) && <p>{t("No hay resultados para este filtro.")}</p>}</>}
      </section>}
      {!audit && tool && <ToolExplainer toolId={tool.id}/>}
      {!audit && <><section className="how-section" id="como-funciona"><div className="section-heading"><h2>{t("Entiende primero. Decide después.")}</h2><p>{t("La auditoría es gratuita. Tú eliges cómo resolver lo que encuentres.")}</p></div><div className="steps"><article><h3>{t("Introduce tu dominio")}</h3><p>{t("Revisamos su configuración pública sin modificar tu web ni tu correo.")}</p></article><article><h3>{t("Llévate un informe claro")}</h3><p>{t("Resultados con evidencias, prioridades y recomendaciones. Descarga tu copia en PDF.")}</p></article><article><h3>{t("Resuélvelo a tu manera")}</h3><p>{site ? t("El análisis y el PDF son gratuitos. Contacta para confirmar el precio y el alcance de la reparación antes de contratar.") : t("Sigue las recomendaciones por tu cuenta o registra tu interés en asistencia profesional.")}</p></article></div></section>
      {!tool && <ServicePaths/>}
      <section className="open-banner"><div><h2>{t("Tu seguridad no debería ser una caja negra.")}</h2><p>{t("Software gratuito bajo AGPLv3. Comprobaciones explicadas, límites claros y ninguna puntuación vendida como garantía.")}</p></div><a className="button secondary" href={localizedHref("/codigo-abierto/")}>{t("Conoce el proyecto")}<ArrowUpRight size={16} aria-hidden/></a></section></>}


      {!busy && (<details className="assistance" id="contacto"><summary>{t("Solicitar ayuda profesional")}<span>{t("No disponible todavía")}</span></summary><Interest/></details>)}</>}
    </main><footer><span>{t("Aramo · Código abierto · AGPLv3")}</span><nav aria-label={t("Legal")}><a href={localizedHref("/privacidad/")}>{t("Privacidad")}</a><a href={localizedHref("/aviso-legal/")}>{t("Aviso legal")}</a><a href={localizedHref("/codigo-abierto/")}>{t("Metodología")}</a></nav></footer></>
}

const root = import.meta.hot?.data.root ?? createRoot(document.getElementById('root')!)
if (import.meta.hot) import.meta.hot.data.root = root
void initializeLocale().then(() => root.render(<App/>))
