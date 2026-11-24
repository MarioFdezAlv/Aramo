import re

from scanners.core import Finding, ScanError, Status

DOC = 'https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/'


def assess_headers(headers, status=200):
    h = {k.lower(): v for k, v in headers.items()}
    findings = []
    html = 'text/html' in h.get('content-type', '').lower()
    csp = h.get('content-security-policy', '')
    directives = {}
    for clause in csp.split(';'):
        words = clause.strip().split()
        if words:
            directives.setdefault(words[0].lower(), words[1:])
    hsts = h.get('strict-transport-security', '')
    age = re.search(r'(?:^|;)\s*max-age\s*=\s*(\d+)\s*(?:;|$)', hsts, re.I)
    script = directives.get('script-src', directives.get('default-src', []))
    frame = directives.get('frame-ancestors', [])
    checks = [
        ('strict-transport-security', 'Strict-Transport-Security', bool(age and int(age[1]) > 0), True,
         'Indica al navegador que use HTTPS en futuras visitas.',
         'Activa HSTS solo cuando HTTPS sea estable; comienza con un max-age corto antes de ampliarlo.', 2),
        ('content-security-policy', 'Content-Security-Policy', bool(script) and not any(
            x in script for x in ("'unsafe-inline'", "'unsafe-eval'", '*', 'https:', 'http:')), html,
         'CSP puede reducir el impacto de inyecciones. Esta revisión es orientativa, no demuestra ausencia de XSS.',
         'Define una CSP adaptada a los recursos de tu web y pruébala primero en modo Report-Only.', 2),
        ('x-content-type-options', 'X-Content-Type-Options', h.get('x-content-type-options', '').lower() == 'nosniff', True,
         'Evita que el navegador adivine tipos MIME inesperados.', 'Configura X-Content-Type-Options: nosniff.', 1),
        ('x-frame-options', 'Protección frente a enmarcado',
         h.get('x-frame-options', '').upper() in {'DENY', 'SAMEORIGIN'} or bool(frame and '*' not in frame), html,
         'Limita qué páginas pueden mostrar tu sitio dentro de un marco; debe ajustarse a integraciones legítimas.',
         "Usa CSP frame-ancestors 'self'/'none' o X-Frame-Options según tus necesidades.", 1),
        ('referrer-policy', 'Referrer-Policy', h.get('referrer-policy', '').lower() in
         {'no-referrer', 'same-origin', 'strict-origin', 'strict-origin-when-cross-origin'}, html,
         'Controla qué información de la URL se comparte al navegar a otros sitios.',
         'Considera strict-origin-when-cross-origin o una política más restrictiva.', 1),
        ('permissions-policy', 'Permissions-Policy', bool(h.get('permissions-policy')) and
         '=' in h.get('permissions-policy', ''), html,
         'Permite limitar capacidades del navegador. Su ausencia no demuestra una vulnerabilidad.',
         'Limita cámara, micrófono y geolocalización si tu aplicación no los necesita.', 1),
    ]
    for key, name, good, applicable, meaning, advice, weight in checks:
        evidence = h.get(key, 'Cabecera no observada.')
        if key == 'x-frame-options' and frame:
            evidence += '; CSP frame-ancestors: ' + ' '.join(frame)
        state = (Status.OK if good else Status.TIP) if applicable else Status.NA
        if status >= 400:
            state = Status.UNKNOWN
        findings.append(Finding('http.' + key, name, 'http', state, 'baja', evidence[:2048], meaning,
            'El efecto depende del contenido y del navegador; no se ha demostrado una explotación.',
            advice, [DOC + name if key != 'x-frame-options' else DOC + 'X-Frame-Options'], weight))
    info = '; '.join(f'{k}: {h[k]}' for k in ('server', 'x-powered-by') if k in h)
    findings.append(Finding('http.disclosure', 'Información del servidor', 'http',
        Status.TIP if info else Status.OK, 'informativa', info[:2048] or 'Sin cabeceras identificativas observadas.',
        'Publicar versiones puede facilitar el reconocimiento, pero ocultarlas no corrige vulnerabilidades.',
        'Puede revelar tecnologías o versiones utilizadas.',
        'Reduce cabeceras innecesarias y prioriza mantener el software actualizado.', [DOC + 'Server'], 1))
    return findings


def run(domain, selector, net):
    findings = []
    try:
        result = net.get('https://' + domain)
        https = result['url'].startswith('https://')
        state = Status.OK if https and result['status'] < 400 else Status.WARN
        findings.append(Finding('http.https', 'Disponibilidad HTTPS', 'http', state, 'media',
            f"HTTP {result['status']}; destino: {result['url']}",
            'Se valida el certificado en cada conexión HTTPS y cada destino de redirección.',
            'Un error HTTP o una bajada a HTTP puede impedir un acceso seguro.',
            'Mantén la web disponible por HTTPS y evita redirecciones hacia HTTP.', [DOC], 3))
        if https:
            findings += assess_headers(result['headers'], result['status'])
    except ScanError as exc:
        findings.append(Finding('http.https', 'Disponibilidad HTTPS', 'http', Status.UNKNOWN, 'informativa',
            str(exc), 'No se pudo inspeccionar la respuesta HTTPS.', 'Las cabeceras no se pueden evaluar.',
            'Revisa HTTPS y vuelve a intentarlo.', [DOC], 3))
    try:
        result = net.get('http://' + domain)
        redirected = len(result['chain']) > 1 and result['url'].startswith('https://')
        findings.append(Finding('http.redirect', 'Redirección HTTP → HTTPS', 'http',
            Status.OK if redirected else Status.TIP, 'media', str(result['chain']),
            'Se comprueba que la navegación desde HTTP termine en HTTPS.',
            'Sin redirección, algunos visitantes podrían utilizar una conexión sin cifrar.',
            'Configura una redirección permanente a HTTPS y revisa sus destinos.', [DOC + 'Location'], 2))
    except ScanError as exc:
        findings.append(Finding('http.redirect', 'Redirección HTTP → HTTPS', 'http', Status.UNKNOWN,
            'informativa', str(exc), 'No se pudo completar la petición HTTP.',
            'No es posible determinar el comportamiento de la redirección.',
            'Comprueba la disponibilidad del puerto 80 y sus redirecciones.', [DOC + 'Location'], 2))
    return findings
