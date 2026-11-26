import { useEffect, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowRight, ArrowUpRight, ChevronDown, Download, Globe2, LockKeyhole,
  Mail, Menu, Moon, ShieldCheck, Sun, X } from 'lucide-react'
import { api, type Audit, type Finding } from './api'
import './styles.css'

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
const info: Record<string, { title: string; paragraphs: string[] }> = {
  '/sobre-nosotros/': { title: 'La seguridad se entiende mejor sin letra pequeña.', paragraphs: [
    'Aramo es un proyecto gratuito y de código abierto para acercar comprobaciones básicas de seguridad a particulares, autónomos y pequeñas empresas.',
    'Consultamos información pública de DNS, certificados, correo y respuestas HTTP. No explotamos vulnerabilidades, no hacemos fuerza bruta y no modificamos los sistemas analizados.',
    'Esta es una versión local de desarrollo. La asistencia profesional se plantea para el futuro; no hay pagos, suscripciones ni contratación disponible.' ] },
  '/privacidad/': { title: 'Tu privacidad, con claridad.', paragraphs: [
    'Borrador para desarrollo local. Antes de un lanzamiento público deberán identificarse el responsable, el contacto de privacidad y las bases legales aplicables.',
    'Los informes contienen el dominio, su configuración pública y los resultados. Sus enlaces aleatorios caducan a los siete días y no se incluyen en buscadores. Quien tenga el enlace puede acceder al informe: no es un documento autenticado.',
    'Para limitar el abuso se usan identificadores temporales derivados de la IP mediante HMAC, no la IP en claro. Las consultas DNS se realizan mediante Cloudflare y los servidores analizados ven la IP del escáner.',
    'El formulario opcional guarda correo, servicio de interés, fecha y versión de consentimiento. Conserva el código de eliminación que recibirás. Retención prevista: 90 días, mediante la herramienta de limpieza manual; la limpieza automática no está activada en esta fase.',
    'Solo se usan cookies técnicas de CSRF y, para administradores, de sesión. La preferencia de tema se guarda en tu navegador. No hay seguimiento publicitario. Las estadísticas son agregadas.' ] },
  '/aviso-legal/': { title: 'Alcance y límites del servicio.', paragraphs: [
    'Borrador para una instalación local. Titular y datos de contacto pendientes antes de cualquier publicación. Este texto no sustituye la revisión legal necesaria para un servicio público.',
    'Las comprobaciones son orientativas, de bajo impacto y sobre información pública. Úsalas únicamente sobre dominios propios o para los que tengas autorización.',
    'La puntuación no certifica que un sistema sea seguro. No cubre autenticación, lógica de negocio, vulnerabilidades de aplicaciones ni todos los posibles fallos de infraestructura.' ] },
  '/codigo-abierto/': { title: 'Abierto por diseño. Gratuito por convicción.', paragraphs: [
    'El código de esta aplicación se distribuye bajo GNU AGPLv3. El software seguirá siendo gratuito y de código abierto aunque en el futuro se ofrezcan servicios profesionales.',
    'El repositorio está preparado localmente en Aramo. Todavía no se ha publicado un repositorio remoto; no se presenta un enlace ficticio.',
    'Puntuación v1.0: cada prueba tiene un peso de 1 a 3. Correcto aporta 100% de su peso; Recomendación 80%; Advertencia 40%; Error 0%. El resultado es la media ponderada sobre las pruebas evaluables.',
    'No verificable y No aplicable no penalizan. La cobertura muestra qué proporción del peso previsto pudo evaluarse, excluyendo lo no aplicable. Si no hay pruebas evaluables no se asigna nota. No compares informes con distinta cobertura como si fueran equivalentes.' ] },
}

function FindingCard({ item }: { item: Finding }) {
  return <details className="finding"><summary><span className={`dot ${tones[item.status]}`} />
    <span className="finding-title">{item.name}<small>Gravedad: {item.severity}</small></span>
    <span className={`status ${tones[item.status]}`}>{item.status}</span><ChevronDown size={17} aria-hidden /></summary>
    <div className="finding-content"><p>{item.explanation}</p><h4>Evidencia técnica</h4><pre>{item.evidence}</pre>
      <h4>Qué puede suponer</h4><p>{item.consequences}</p><h4>Cómo mejorarlo</h4><p>{item.recommendation}</p>
      <div className="references">{item.docs.map((url, i) => <a key={url} href={url} target="_blank" rel="noopener noreferrer">Documentación oficial {item.docs.length > 1 ? i + 1 : ''}<ArrowUpRight size={14}/></a>)}</div>
      <small>Peso en la puntuación: {item.weight}</small></div></details>
}

function Interest() {
  const [message, setMessage] = useState(''), [token, setToken] = useState(''), [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setBusy(true); setMessage('')
    const form = new FormData(e.currentTarget)
    try { const result = await api<{ detail: string; delete_token: string }>('/api/leads/', { email: form.get('email'), service: form.get('service'), consent: form.get('consent') === 'on' }); setMessage(result.detail); setToken(result.delete_token) }
    catch (err) { setMessage(err instanceof Error ? err.message : 'No se pudo enviar.') } finally { setBusy(false) }
  }
  return <section className="interest"><div><span className="eyebrow">Asistencia profesional · Próximamente</span><h2>¿Necesitas ayuda con los resultados?</h2>
    <p>Estamos valorando ofrecer ayuda profesional. Todavía no está disponible. Puedes dejar tu interés, sin compromiso ni contratación.</p></div>
    <form onSubmit={submit}><label htmlFor="interest-email">Tu correo</label><input id="interest-email" name="email" type="email" required autoComplete="email" maxLength={254} placeholder="tu@dominio.es"/>
      <label htmlFor="interest-service">¿Dónde necesitas ayuda?</label><select id="interest-service" name="service"><option value="integral">Seguridad del dominio</option><option value="correo">Correo electrónico</option><option value="spf">SPF</option><option value="dkim">DKIM</option><option value="dmarc">DMARC</option><option value="tls">Certificados TLS</option><option value="dns">DNS</option><option value="cabeceras">Cabeceras HTTP</option></select>
      <label className="checkbox"><input type="checkbox" name="consent" required/><span>Acepto el tratamiento de mi correo para registrar este interés según la <a href="/privacidad/">política de privacidad</a>.</span></label>
      <button className="button secondary" disabled={busy || !!token}>{busy ? 'Guardando…' : 'Registrar mi interés'}<ArrowRight size={16}/></button>
      {message && <p role="status">{message}</p>}{token && <div className="token"><strong>Tu código de eliminación</strong><code>{token}</code><p>Guárdalo: no volverá a mostrarse.</p></div>}</form></section>
}

function DeleteInterest() {
  const [message, setMessage] = useState('')
  async function remove(e: FormEvent<HTMLFormElement>) { e.preventDefault(); const data = new FormData(e.currentTarget)
    try { await api('/api/leads/delete/', { token: data.get('token') }); setMessage('Tus datos de interés se han eliminado.') }
    catch (err) { setMessage(err instanceof Error ? err.message : 'No se pudo eliminar.') }
  }
  return <form className="delete-form" onSubmit={remove}><h2>Eliminar mi solicitud de interés</h2><label htmlFor="delete-code">Código de eliminación</label><input name="token" id="delete-code" required maxLength={128}/><button className="button secondary">Eliminar mis datos</button><p role="status">{message}</p></form>
}

function App() {
  const path = window.location.pathname.replace(/\/?$/, '/')
  const tool = tools.find(t => path === `/herramientas/${t.id}/`)
  const information = info[path]
  const [dark, setDark] = useState(() => { try { return localStorage.getItem('aramo-theme') === 'dark' } catch { return false } })
  const [menu, setMenu] = useState(false), [domain, setDomain] = useState(''), [selector, setSelector] = useState('')
  const [audit, setAudit] = useState<Audit | null>(null), [error, setError] = useState(''), [submitting, setSubmitting] = useState(false)
  const [filter, setFilter] = useState('all')
  const busy = submitting || !!audit && ['queued', 'running'].includes(audit.state)
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; try { localStorage.setItem('aramo-theme', dark ? 'dark' : 'light') } catch { /* Storage may be disabled. */ } }, [dark])
  useEffect(() => { document.title = `${information?.title || (tool ? `Comprobar ${tool.title}` : 'Seguridad para tu dominio')} · Aramo` }, [information, tool])
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('id')
    if (!id) return
    if (!/^[a-f0-9-]{36}$/.test(id)) { setError('Identificador de informe no válido.'); return }
    const controller = new AbortController()
    api<Audit>(`/api/audits/${id}/`, undefined, controller.signal).then(setAudit).catch(e => { if (!controller.signal.aborted) setError(e.message) })
    return () => controller.abort()
  }, [])
  useEffect(() => {
    if (!audit || !['queued', 'running'].includes(audit.state)) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      api<Audit>(`/api/audits/${audit.id}/`, undefined, controller.signal).then(setAudit)
        .catch(e => { if (!controller.signal.aborted) { setError(e.message); setAudit({ ...audit, state: 'polling-error' }) } })
    }, 2500)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [audit])
  async function submit(e: FormEvent) {
    e.preventDefault(); setError(''); setSubmitting(true); setAudit(null)
    try { const result = await api<Audit>('/api/audits/', { domain, selector, tool: tool?.id || 'all' }); setAudit(result); window.history.replaceState(null, '', `/auditoria/?id=${result.id}`) }
    catch (err) { setError(err instanceof Error ? err.message : 'No se pudo iniciar la auditoría.') }
    finally { setSubmitting(false) }
  }
  const unknownPath = !tool && !information && !['/', '/auditoria/'].includes(path)
  return <><a className="skip" href="#main">Saltar al contenido</a><header className="header"><a href="/" className="brand" aria-label="Aramo, inicio">Aramo</a>
    <nav aria-label="Principal" className={menu ? 'nav open' : 'nav'}><a href="/#herramientas">Herramientas</a><a href="/sobre-nosotros/">El proyecto</a><a href="/codigo-abierto/">Código abierto<ArrowUpRight size={14}/></a></nav>
    <div className="header-actions"><button className="icon-button" aria-label={dark ? 'Activar modo claro' : 'Activar modo oscuro'} onClick={() => setDark(!dark)}>{dark ? <Sun size={20}/> : <Moon size={20}/>}</button><button className="icon-button mobile-menu" aria-label="Menú" aria-expanded={menu} onClick={() => setMenu(!menu)}>{menu ? <X/> : <Menu/>}</button></div></header>
    <main id="main">
      {unknownPath ? <section className="prose"><h1>Página no encontrada.</h1><a href="/">Volver al inicio</a></section> : information ? <section className="prose"><span className="eyebrow">Aramo · El proyecto</span><h1>{information.title}</h1>{information.paragraphs.map(p => <p key={p}>{p}</p>)}{path === '/privacidad/' && <DeleteInterest/>}</section> : <>
      {!audit && <section className="hero"><div className="hero-main"><p className="release">Seguridad que puedes entender</p><h1>{tool ? `Comprobar ${tool.title}` : 'Analizar un dominio'}</h1><p className="hero-description">{tool ? tool.text : 'Descubre qué está bien, qué necesita atención y cómo mejorar la seguridad de tu web y tu correo.'}</p><p className="hero-caption"><ShieldCheck size={17}/>Análisis gratuito · Sin registro</p><a className="hero-link" href="#como-funciona">Qué encontrarás en tu informe <ArrowRight size={16}/></a></div><div className="analysis-workspace">
        <div className="workspace-heading"><Globe2 size={20}/><span>Tu dominio, bajo la lupa</span><span className="free-tag">Gratis</span></div>
        <form onSubmit={submit} className="audit-form"><label htmlFor="domain">¿Qué dominio quieres comprobar?</label><div className="domain-field"><input id="domain" value={domain} onChange={e => setDomain(e.target.value)} placeholder="tudominio.es" required maxLength={253} autoComplete="off" autoCapitalize="none" spellCheck={false} disabled={busy}/><button className="button primary" disabled={busy}>{submitting ? 'Iniciando…' : 'Analizar dominio'}</button></div>
          <details className="advanced" open={tool?.id === 'dkim'}><summary>¿Tienes un selector DKIM? <ChevronDown size={14}/></summary><label htmlFor="selector">Selector DKIM (opcional)</label><input id="selector" value={selector} onChange={e => setSelector(e.target.value)} placeholder="Ejemplo: selector1" maxLength={100}/><small>Sin selector, DKIM se mostrará como «No verificable».</small></details>
          <p className="form-note">Utiliza un dominio propio o autorizado.</p><div className="workspace-foot"><Download size={15}/><span>Informe PDF incluido</span><span>DNS · Correo · TLS · HTTP</span></div></form>
        <details className="scope"><summary>Qué incluye el análisis</summary><p>Consultas DNS, políticas de correo, certificado TLS y cabeceras HTTP. El informe incluye evidencias, recomendaciones y una copia en PDF.</p><p>No se realizan ataques ni se modifica el dominio. Los resultados reflejan solo las comprobaciones realizadas, no garantizan la seguridad del sistema.</p></details></div></section>}
      {error && <div className="notice error" role="alert">{error} {audit?.state === 'polling-error' && <button onClick={() => window.location.reload()}>Reintentar consulta</button>}</div>}
      {audit && <section className="results"><a href="/" className="back">← Analizar otro dominio</a><div className="results-heading"><div><span className="eyebrow">Informe de configuración</span><h1>{audit.domain}</h1><p>{audit.cached ? 'Resultado reciente reutilizado (máximo 15 minutos).' : 'Comprobaciones de bajo impacto sobre información pública.'}</p></div>{audit.state === 'completed' && <a className="button secondary" href={`/api/audits/${audit.id}/pdf/`}><Download size={17}/> Descargar PDF</a>}</div>
        {['queued', 'running'].includes(audit.state) && <div className="progress-panel" role="status" aria-live="polite"><strong>{audit.state === 'queued' ? 'En cola. Tu auditoría está preparada.' : 'Comprobando la configuración…'}</strong><progress max={100} value={audit.progress} aria-label="Progreso de auditoría"/><p>{audit.progress}% · El progreso avanza cuando termina cada categoría. Una auditoría completa puede tardar varios minutos.</p></div>}
        {audit.state === 'failed' && <div className="notice error" role="alert">{audit.error} <a href="/">Volver a intentarlo</a></div>}
        {audit.state === 'completed' && <div className="score-panel"><div className="score-number">{audit.score.value ?? '—'}<span>/100</span></div><div><h2>Resumen del análisis</h2><p>Cobertura: <strong>{audit.score.coverage}%</strong> · {audit.score.assessed} comprobaciones evaluables de {audit.score.total}.</p><p>La nota solo refleja estas comprobaciones. Un resultado alto no garantiza que el dominio sea seguro.</p><a href="/codigo-abierto/">Cómo calculamos la puntuación <ArrowUpRight size={14}/></a></div></div>}
        {audit.findings.length > 0 && <><div className="filter-row"><h2>Resultados por categoría</h2><label>Mostrar <select value={filter} onChange={e => setFilter(e.target.value)}><option value="all">Todos los resultados</option><option value="attention">Recomendaciones y problemas</option><option value="unknown">No verificables</option></select></label></div>
          {Object.entries(categories).map(([key, title]) => { const items = audit.findings.filter(f => f.category === key && (filter === 'all' || filter === 'unknown' && f.status === 'No verificable' || filter === 'attention' && ['Recomendación', 'Advertencia', 'Error'].includes(f.status))); return items.length > 0 && <section className="category" key={key}><h3>{title}<span>{items.length}</span></h3>{items.map(f => <FindingCard key={f.id} item={f}/>)}</section> })}
          {!audit.findings.some(f => filter === 'all' || filter === 'unknown' && f.status === 'No verificable' || filter === 'attention' && ['Recomendación', 'Advertencia', 'Error'].includes(f.status)) && <p>No hay resultados para este filtro.</p>}</>}
      </section>}
      {!audit && <><section className="how-section" id="como-funciona"><div className="section-heading"><span className="eyebrow">Del diagnóstico a la solución</span><h2>Entiende primero. Decide después.</h2><p>La auditoría es gratuita. Tú eliges cómo resolver lo que encuentres.</p></div><div className="steps"><article><span className="step-number">01</span><h3>Introduce tu dominio</h3><p>Revisamos su configuración pública sin modificar tu web ni tu correo.</p></article><article><span className="step-number">02</span><h3>Llévate un informe claro</h3><p>Resultados con evidencias, prioridades y recomendaciones. Descarga tu copia en PDF.</p></article><article><span className="step-number">03</span><h3>Resuélvelo a tu manera</h3><p>Sigue las recomendaciones por tu cuenta o registra tu interés en asistencia profesional.</p></article></div></section>
      <section className="tools-section" id="herramientas"><div className="tools-intro"><span className="eyebrow">Seis herramientas. Un mismo criterio.</span><h2>Comprobaciones individuales</h2><p>Para revisar solo lo que necesitas.</p><a className="text-link" href="/codigo-abierto/">Explora la metodología <ArrowUpRight size={14}/></a></div><div className="tools-grid">{tools.map(t => <a className="tool-card" key={t.id} href={`/herramientas/${t.id}/`}><t.icon size={20} aria-hidden/><h3>{t.title}</h3><p>{t.text}</p><span aria-hidden>→</span></a>)}</div></section>
      <section className="open-banner"><div><span className="eyebrow">Transparencia desde el principio</span><h2>Tu seguridad no debería ser una caja negra.</h2><p>Software gratuito bajo AGPLv3. Comprobaciones explicadas, límites claros y ninguna puntuación vendida como garantía.</p></div><a className="button secondary" href="/codigo-abierto/">Conoce el proyecto <ArrowUpRight size={16}/></a></section></>}


      {!busy && <details className="assistance"><summary>Solicitar ayuda profesional <span>No disponible todavía</span></summary><Interest/></details>}</>}
    </main><footer><span>Aramo · Código abierto · AGPLv3</span><nav aria-label="Legal"><a href="/privacidad/">Privacidad</a><a href="/aviso-legal/">Aviso legal</a><a href="/codigo-abierto/">Metodología</a></nav></footer></>
}

createRoot(document.getElementById('root')!).render(<App/>)
