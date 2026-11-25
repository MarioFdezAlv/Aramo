import { useEffect, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowRight, ArrowUpRight, Check, ChevronDown, CircleHelp, Download, Globe2, LockKeyhole,
  Mail, Menu, Moon, ShieldCheck, Sun, X } from 'lucide-react'
import { api, type Audit, type Finding } from './api'
import './styles.css'

const tools = [
  { id: 'dns', title: 'DNS', text: 'La base de tu presencia online.', icon: Globe2 },
  { id: 'spf', title: 'SPF', text: 'Quién puede enviar correo por ti.', icon: Mail },
  { id: 'dmarc', title: 'DMARC', text: 'Tu política frente a la suplantación.', icon: ShieldCheck },
  { id: 'dkim', title: 'DKIM', text: 'La clave que firma tus mensajes.', icon: Mail },
  { id: 'ssl', title: 'SSL / TLS', text: 'Confianza y cifrado de tu conexión.', icon: LockKeyhole },
  { id: 'cabeceras-http', title: 'Cabeceras HTTP', text: 'Protecciones para tus visitantes.', icon: ShieldCheck },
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
    'El repositorio está preparado localmente en AuditorCiber. Todavía no se ha publicado un repositorio remoto; no se presenta un enlace ficticio.',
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
  return <section className="interest"><div><span className="eyebrow">Un siguiente paso, cuando tú quieras</span><h2>Entenderlo es el primer paso.<br/>Resolverlo puede ser el siguiente.</h2>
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
  return <><a className="skip" href="#main">Saltar al contenido</a><header className="header"><a href="/" className="brand" aria-label="Aramo, inicio"><span className="brand-icon"><ShieldCheck size={23}/></span>Aramo<span className="brand-period">.</span></a>
    <nav aria-label="Principal" className={menu ? 'nav open' : 'nav'}><a href="/#herramientas">Herramientas</a><a href="/sobre-nosotros/">El proyecto</a><a href="/codigo-abierto/">Código abierto<ArrowUpRight size={14}/></a></nav>
    <div className="header-actions"><button className="icon-button" aria-label={dark ? 'Activar modo claro' : 'Activar modo oscuro'} onClick={() => setDark(!dark)}>{dark ? <Sun size={20}/> : <Moon size={20}/>}</button><button className="icon-button mobile-menu" aria-label="Menú" aria-expanded={menu} onClick={() => setMenu(!menu)}>{menu ? <X/> : <Menu/>}</button></div></header>
    <main id="main">
      {unknownPath ? <section className="prose"><h1>Página no encontrada.</h1><a href="/">Volver al inicio</a></section> : information ? <section className="prose"><span className="eyebrow">Aramo · El proyecto</span><h1>{information.title}</h1>{information.paragraphs.map(p => <p key={p}>{p}</p>)}{path === '/privacidad/' && <DeleteInterest/>}</section> : <>
      {!audit && <section className="hero"><div className="hero-main"><div className="release"><span/> Gratuito · Sin registro · Código abierto</div><h1>{tool ? <>Comprueba <em>{tool.title}.</em><br/>Entiende el resultado.</> : <>La seguridad de tu dominio,<br/><em>un poco más clara.</em></>}</h1><p className="hero-description">{tool ? tool.text + ' Una comprobación concreta, con evidencia y pasos para mejorar.' : 'Descubre cómo están protegidos tu web y tu correo. Sin tecnicismos innecesarios, sin alarmas exageradas.'}</p>
        <form onSubmit={submit} className="audit-form"><label htmlFor="domain">¿Qué dominio quieres comprobar?</label><div className="domain-field"><Globe2 size={21} aria-hidden/><input id="domain" value={domain} onChange={e => setDomain(e.target.value)} placeholder="tudominio.es" required maxLength={253} autoComplete="off" autoCapitalize="none" spellCheck={false} disabled={busy}/><button className="button primary" disabled={busy}>{submitting ? 'Iniciando…' : 'Analizar dominio'}<ArrowRight size={17}/></button></div>
          <details className="advanced" open={tool?.id === 'dkim'}><summary>¿Tienes un selector DKIM? <ChevronDown size={14}/></summary><label htmlFor="selector">Selector DKIM (opcional)</label><input id="selector" value={selector} onChange={e => setSelector(e.target.value)} placeholder="Ejemplo: selector1" maxLength={100}/><small>Sin selector, DKIM se mostrará como «No verificable».</small></details>
          <p className="form-note"><LockKeyhole size={13}/> Solo consultas de bajo impacto. Usa dominios propios o autorizados.</p></form></div>
        <aside className="hero-aside"><span className="card-label">Una visión de conjunto</span><div className="orbit"><ShieldCheck size={44}/><span className="orbit-point"/></div><h2>Menos incertidumbre.<br/>Más contexto.</h2><p>Cuatro capas que ayudan a entender tu configuración.</p><ul>{['DNS y resolución', 'Protección del correo', 'Certificados y conexión', 'Cabeceras de tu web'].map((label, i) => <li key={label}><span>0{i + 1}</span>{label}<ArrowUpRight size={15}/></li>)}</ul><div className="card-bottom"><CircleHelp size={15}/> Comprobaciones, no una garantía de seguridad.</div></aside></section>}
      {error && <div className="notice error" role="alert">{error} {audit?.state === 'polling-error' && <button onClick={() => window.location.reload()}>Reintentar consulta</button>}</div>}
      {audit && <section className="results"><a href="/" className="back">← Analizar otro dominio</a><div className="results-heading"><div><span className="eyebrow">Informe de configuración</span><h1>{audit.domain}</h1><p>{audit.cached ? 'Resultado reciente reutilizado (máximo 15 minutos).' : 'Comprobaciones de bajo impacto sobre información pública.'}</p></div>{audit.state === 'completed' && <a className="button secondary" href={`/api/audits/${audit.id}/pdf/`}><Download size={17}/> Descargar PDF</a>}</div>
        {['queued', 'running'].includes(audit.state) && <div className="progress-panel" role="status" aria-live="polite"><strong>{audit.state === 'queued' ? 'En cola. Tu auditoría está preparada.' : 'Comprobando la configuración…'}</strong><progress max={100} value={audit.progress} aria-label="Progreso de auditoría"/><p>{audit.progress}% · El progreso avanza cuando termina cada categoría. Una auditoría completa puede tardar varios minutos.</p></div>}
        {audit.state === 'failed' && <div className="notice error" role="alert">{audit.error} <a href="/">Volver a intentarlo</a></div>}
        {audit.state === 'completed' && <div className="score-panel"><div className="score-number">{audit.score.value ?? '—'}<span>/100</span></div><div><h2>Una referencia, no un certificado.</h2><p>Cobertura: <strong>{audit.score.coverage}%</strong> · {audit.score.assessed} comprobaciones evaluables de {audit.score.total}.</p><p>La nota solo refleja estas comprobaciones. Un resultado alto no garantiza que el dominio sea seguro.</p><a href="/codigo-abierto/">Cómo calculamos la puntuación <ArrowUpRight size={14}/></a></div></div>}
        {audit.findings.length > 0 && <><div className="filter-row"><h2>Los detalles importan.</h2><label>Mostrar <select value={filter} onChange={e => setFilter(e.target.value)}><option value="all">Todos los resultados</option><option value="attention">Recomendaciones y problemas</option><option value="unknown">No verificables</option></select></label></div>
          {Object.entries(categories).map(([key, title]) => { const items = audit.findings.filter(f => f.category === key && (filter === 'all' || filter === 'unknown' && f.status === 'No verificable' || filter === 'attention' && ['Recomendación', 'Advertencia', 'Error'].includes(f.status))); return items.length > 0 && <section className="category" key={key}><h3>{title}<span>{items.length}</span></h3>{items.map(f => <FindingCard key={f.id} item={f}/>)}</section> })}
          {!audit.findings.some(f => filter === 'all' || filter === 'unknown' && f.status === 'No verificable' || filter === 'attention' && ['Recomendación', 'Advertencia', 'Error'].includes(f.status)) && <p>No hay resultados para este filtro.</p>}</>}
      </section>}
      {!audit && <><section className="principles"><div><Check size={20}/><h3>Sin tocar tu sistema</h3><p>Consultamos. No modificamos.</p></div><div><Check size={20}/><h3>Resultados con contexto</h3><p>Qué ocurre, qué implica y cómo mejorarlo.</p></div><div><Check size={20}/><h3>Tu informe, descargable</h3><p>Guarda el PDF y revísalo a tu ritmo.</p></div></section>
      <section className="tools-section" id="herramientas"><div className="section-heading"><div><span className="eyebrow">Ve directamente a lo que necesitas</span><h2>Una herramienta para cada capa.</h2></div><p>Mismo motor de análisis.<br/>Una pregunta más concreta.</p></div><div className="tools-grid">{tools.map(t => <a className="tool-card" key={t.id} href={`/herramientas/${t.id}/`}><t.icon size={25}/><ArrowUpRight className="tool-arrow" size={18}/><h3>{t.title}</h3><p>{t.text}</p></a>)}</div></section>
      <section className="how"><span className="eyebrow">Simple desde el principio</span><h2>Del dominio a una decisión informada.</h2><div>{[['01', 'Escribe tu dominio', 'Sin crear una cuenta ni dejar tu correo.'], ['02', 'Revisamos lo esencial', 'DNS, correo, TLS y cabeceras con límites de uso razonables.'], ['03', 'Entiende y mejora', 'Lee las evidencias y sigue las recomendaciones a tu ritmo.']].map(([n, title, text]) => <article key={n}><span>{n}</span><h3>{title}</h3><p>{text}</p></article>)}</div></section></>}
      {!busy && <Interest/>}</>}
    </main><footer><div><a href="/" className="brand">Aramo.</a><p>Seguridad comprensible. Código abierto.</p><small>Versión local de desarrollo · AGPLv3</small></div><nav aria-label="Legal"><a href="/privacidad/">Privacidad</a><a href="/aviso-legal/">Aviso legal</a><a href="/codigo-abierto/">Código abierto</a></nav><span>Sin promesas imposibles.<br/>Con información útil.</span></footer></>
}

createRoot(document.getElementById('root')!).render(<App/>)
