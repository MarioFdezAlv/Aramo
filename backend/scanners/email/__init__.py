import base64
import ipaddress
import re

from cryptography.hazmat.primitives.serialization import load_der_public_key

from scanners.core import Finding, ScanError, Status
from scanners.network import domain_name

SPF_DOC = 'https://www.rfc-editor.org/rfc/rfc7208'
DMARC_DOC = 'https://www.rfc-editor.org/rfc/rfc7489'


def tags(record):
    result = {}
    for item in record.split(';'):
        item = item.strip()
        if not item:
            continue
        if '=' not in item:
            raise ScanError('Etiqueta sin valor.')
        key, value = item.split('=', 1)
        key = key.strip()
        if key in result:
            raise ScanError('Etiqueta duplicada.')
        result[key] = value.strip()
    return result


def spf_dns_name(value):
    # SPF DNS owners may contain underscores; HTTP host validation stays strict.
    if not isinstance(value, str):
        raise ScanError('Dominio no válido.')
    value = value.strip().rstrip('.').lower()
    try:
        value = value.encode('idna').decode('ascii')
    except UnicodeError:
        raise ScanError('Dominio no válido.') from None
    # Reuse public suffix/length/syntax restrictions without forbidding DNS underscores.
    domain_name(value.replace('_', 'a'))
    return value


def spf_analysis(domain, dns):
    """Bounded recursive static analysis, NOT a message-specific SPF evaluator."""
    count = 0
    warnings = []
    unresolved = []

    def walk(host, stack):
        nonlocal count
        if host in stack:
            raise ScanError('Ciclo en include/redirect SPF.')
        records = [r for r in dns.records(host, 'TXT') if r.lower().startswith('v=spf1')]
        if len(records) != 1:
            raise ScanError('Se necesita exactamente un registro SPF por dominio referenciado.')
        terms = records[0].split()
        if not terms or terms[0] != 'v=spf1':
            raise ScanError('Versión SPF no válida.')
        # Validate every term even if an earlier `all` makes it unreachable.
        for term in terms[1:]:
            token = term.lstrip('+-~?')
            if not token or (term[0] in '+-~?' and len(term) > 1 and term[1] in '+-~?'):
                raise ScanError('Calificador SPF no válido.')
            if '=' in token:
                key, value = token.split('=', 1)
                if term[0] in '+-~?' or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_.-]*', key) or not value:
                    raise ScanError('Modificador SPF no válido.')
                if key in {'redirect', 'exp'} and '%' not in value:
                    spf_dns_name(value)
                continue
            kind = re.split(r'[:/]', token)[0]
            if kind == 'all' and token != 'all':
                raise ScanError('Sintaxis all no válida.')
            if kind in {'include', 'exists'}:
                if ':' not in token or not token.split(':', 1)[1]:
                    raise ScanError('Mecanismo SPF sin dominio.')
                target = token.split(':', 1)[1]
                if '%' not in target:
                    spf_dns_name(target)
            elif kind in {'a', 'mx'}:
                match = re.fullmatch(r'(a|mx)(?::([^/]+))?(?:/(\d+))?(?://(\d+))?', token)
                if not match or (match[3] and int(match[3]) > 32) or (match[4] and int(match[4]) > 128):
                    raise ScanError('Sintaxis o prefijo CIDR SPF inválido.')
                if match[2] and '%' not in match[2]:
                    spf_dns_name(match[2])
            elif kind == 'ptr':
                if '/' in token or token.endswith(':'):
                    raise ScanError('Sintaxis ptr no válida.')
                if ':' in token and '%' not in token:
                    spf_dns_name(token.split(':', 1)[1])
                warnings.append('El mecanismo ptr está desaconsejado por su coste y fiabilidad.')
            elif kind in {'ip4', 'ip6'}:
                try:
                    parsed = ipaddress.ip_network(token.split(':', 1)[1], strict=False)
                    if parsed.version != (4 if kind == 'ip4' else 6):
                        raise ValueError
                except (ValueError, IndexError):
                    raise ScanError('Red IP no válida en SPF.') from None
            elif kind != 'all':
                raise ScanError('Mecanismo SPF desconocido.')
        modifiers = set()
        for index, term in enumerate(terms[1:]):
            qualifier = term[0] if term[0] in '+-~?' else '+'
            token = term[1:] if term[0] in '+-~?' else term
            if '=' in token:
                kind, target = token.split('=', 1)
                if kind in modifiers:
                    raise ScanError('Modificador SPF repetido.')
                modifiers.add(kind)
                if kind != 'redirect':
                    continue
                if any(t.lstrip('+-~?') == 'all' for t in terms[1:]):
                    continue  # redirect ignored when all is present (RFC 7208)
            else:
                kind = re.split(r'[:/]', token)[0]
                target = token.split(':', 1)[1] if ':' in token else host
            if kind not in {'all', 'ip4', 'ip6', 'a', 'mx', 'ptr', 'exists', 'include', 'redirect'}:
                raise ScanError('Mecanismo SPF desconocido.')
            if kind == 'all':
                if token != 'all':
                    raise ScanError('Sintaxis all no válida.')
                if qualifier in {'+', '?'}:
                    warnings.append('Política all permisiva o neutral.')
                if qualifier == '~':
                    warnings.append('Softfail (~all): política transitoria, no rechazo estricto.')
                if index < len(terms) - 2:
                    warnings.append('Hay mecanismos posteriores a all que nunca se evalúan.')
                break
            if kind in {'ip4', 'ip6'}:
                if ':' not in token:
                    raise ScanError('Mecanismo IP sin dirección.')
                try:
                    network = ipaddress.ip_network(target, strict=False)
                except ValueError:
                    raise ScanError('Red IP no válida en SPF.') from None
                if network.version != (4 if kind == 'ip4' else 6):
                    raise ScanError('Familia IP incorrecta en SPF.')
                if network.prefixlen == 0:
                    warnings.append('SPF autoriza una red que abarca todas las direcciones.')
            if kind in {'a', 'mx', 'ptr', 'exists', 'include', 'redirect'}:
                count += 1
                if count > 10:
                    raise ScanError('El recorrido estático supera el límite de 10 términos con consultas DNS.')
            if '%' in target:
                unresolved.append('Macros SPF: necesitan contexto de un mensaje real.')
                continue
            if kind in {'include', 'redirect'}:
                if kind == 'include' and ':' not in token:
                    raise ScanError('Include SPF sin dominio.')
                walk(spf_dns_name(target), stack | {host})
            if kind in {'a', 'mx', 'ptr', 'exists'}:
                unresolved.append('a/mx/ptr/exists: las consultas efectivas dependen del emisor; no se evalúa un mensaje.')
        return records[0]

    record = walk(domain, set())
    return record, count, sorted(set(warnings)), sorted(set(unresolved))


def run(domain, selector, net, only=None):
    findings = []

    def add(key, name, status, evidence, explanation, recommendation, docs, severity='media', weight=3):
        findings.append(Finding('email.' + key, name, 'email', status, severity, evidence,
            explanation, 'Una configuración incorrecta puede facilitar suplantaciones o afectar a la entrega del correo.',
            recommendation, [docs], weight))

    def check_spf():
        values = [r for r in net.dns.records(domain, 'TXT') if r.lower().startswith('v=spf1')]
        if not values:
            add('spf', 'SPF', Status.WARN, 'Sin registro SPF.', 'No se publica una política SPF.',
                'Publica un único SPF que incluya solo a tus emisores autorizados.', SPF_DOC)
            return
        if len(values) != 1:
            add('spf', 'SPF', Status.ERROR, '\n'.join(values), 'Múltiples registros SPF producen permerror.',
                'Combina los emisores en un único registro SPF.', SPF_DOC)
            return
        try:
            record, count, warnings, unknown = spf_analysis(domain, net.dns)
            add('spf', 'Política SPF', Status.WARN if warnings else Status.OK, record,
                '; '.join(warnings) or 'La política supera el análisis estático básico.',
                'Verifica tus emisores antes de endurecer all; prueba envíos reales.', SPF_DOC)
            add('spf.lookups', 'Límite de consultas SPF', Status.UNKNOWN if unknown else Status.OK,
                f'{count} términos con consultas en el recorrido estático. ' + ' '.join(unknown),
                'El límite es de 10 términos evaluados. El recorrido estático no sustituye una evaluación por mensaje.',
                'Reduce includes innecesarios y valida con IP, MAIL FROM y HELO de tus emisores.', SPF_DOC)
        except ScanError as exc:
            # A DNS timeout is not a syntax failure.
            if 'consulta DNS' in str(exc) or 'Presupuesto' in str(exc) or 'Tiempo' in str(exc):
                raise
            add('spf', 'SPF', Status.WARN if 'recorrido estático' in str(exc) else Status.ERROR, str(exc),
                'El recorrido estático detectó un riesgo; las consultas reales dependen de cada mensaje.' if 'recorrido estático' in str(exc) else 'El análisis estático detectó una configuración problemática.',
                'Corrige la sintaxis, ciclos o límites indicados antes de publicar.', SPF_DOC)

    def check_dmarc():
        values = [r for r in net.dns.records('_dmarc.' + domain, 'TXT') if r.startswith('v=DMARC1')]
        if not values:
            add('dmarc', 'DMARC', Status.UNKNOWN, 'No hay DMARC en el nombre exacto consultado.',
                'Podría heredarse una política del dominio organizativo; esta versión no resuelve esa herencia.',
                'Consulta la política del dominio organizativo o publica una política explícita.', DMARC_DOC)
            return
        try:
            if len(values) != 1:
                raise ScanError('Múltiples registros DMARC.')
            data = tags(values[0])
            if (list(data)[:2] != ['v', 'p'] or data.get('v') != 'DMARC1'
                    or data.get('p') not in {'none', 'quarantine', 'reject'}):
                raise ScanError('Versión, orden o política DMARC inválida.')
            for key in ('adkim', 'aspf'):
                if data.get(key, 'r') not in {'r', 's'}:
                    raise ScanError('Alineación DMARC inválida.')
            if data.get('sp', 'none') not in {'none', 'quarantine', 'reject'}:
                raise ScanError('Política de subdominios inválida.')
            if not data.get('pct', '100').isdigit() or not 0 <= int(data.get('pct', '100')) <= 100:
                raise ScanError('Porcentaje DMARC inválido.')
            for key in ('rua', 'ruf'):
                if key in data and any(not re.fullmatch(r'mailto:[^\s,@]+@[^\s,!]+(?:!\d+[kmgt]?)?', uri.strip())
                                       for uri in data[key].split(',')):
                    raise ScanError('URI de informes DMARC inválida.')
            limited = data['p'] == 'none' or int(data.get('pct', '100')) < 100
            add('dmarc', 'DMARC', Status.TIP if limited else Status.OK, values[0],
                'Política de observación o aplicación parcial.' if limited else 'Política de protección publicada; no se verifica la alineación de mensajes reales.',
                'Analiza los informes y pasa gradualmente a quarantine/reject sin bloquear correo legítimo.', DMARC_DOC)
        except ScanError as exc:
            add('dmarc', 'DMARC', Status.ERROR, str(exc), 'Registro DMARC inválido.',
                'Publica un único registro con v=DMARC1; p=none/quarantine/reject.', DMARC_DOC)

    def check_dkim():
        doc = 'https://www.rfc-editor.org/rfc/rfc6376'
        if not selector:
            add('dkim', 'DKIM', Status.UNKNOWN, 'No se ha proporcionado un selector.',
                'No es posible deducir todos los selectores DKIM de un dominio.',
                'Indica el selector de tu proveedor o el campo s= de una firma DKIM.', doc, 'informativa')
            return
        values = net.dns.records(f'{selector}._domainkey.{domain}', 'TXT')
        if not values:
            add('dkim', 'DKIM', Status.WARN, 'No existe TXT para el selector indicado.',
                'Este resultado solo afecta al selector consultado, no a todos los posibles selectores.',
                'Comprueba el selector y publica la clave indicada por tu proveedor.', doc)
            return
        try:
            if len(values) != 1:
                raise ValueError
            data = tags(values[0])
            if data.get('v', 'DKIM1') != 'DKIM1' or 'p' not in data:
                raise ValueError
            if not data['p']:
                add('dkim', 'DKIM', Status.WARN, 'Clave revocada (p vacío).', 'El selector ya no autoriza firmas.',
                    'Usa el selector activo o publica una clave nueva.', doc)
                return
            raw = base64.b64decode(re.sub(r'\s', '', data['p']), validate=True)
            kind = data.get('k', 'rsa')
            if kind == 'rsa':
                key = load_der_public_key(raw)
                from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
                if not isinstance(key, RSAPublicKey):
                    raise ValueError
                weak = key.key_size < 2048
                evidence = f'Selector {selector}; RSA {key.key_size} bits.'
            elif kind == 'ed25519' and len(raw) == 32:
                weak, evidence = False, f'Selector {selector}; Ed25519.'
            else:
                raise ValueError
            add('dkim', 'DKIM', Status.TIP if weak else Status.OK, evidence,
                'Clave pública válida; no se comprueba ninguna firma de un mensaje real.',
                'Usa claves actuales y comprueba firmas reales en tus envíos.', doc)
        except (ValueError, ScanError):
            add('dkim', 'DKIM', Status.ERROR, 'Clave o etiquetas DKIM inválidas.',
                'No se pudo interpretar la clave del selector.', 'Revisa el TXT completo y la clave pública.', doc)

    def check_mx():
        mx = net.dns.records(domain, 'MX')
        null = [r for r in mx if r.split()[-1] == '.']
        if null:
            valid = mx == ['0 .']
            add('mx', 'Recepción de correo (MX)', Status.NA if valid else Status.ERROR, '\n'.join(mx),
                'Null MX declara que no se recibe correo.' if valid else 'Null MX incompatible con otros MX.',
                'Mantén Null MX solo si no recibes correo.', 'https://www.rfc-editor.org/rfc/rfc7505', 'informativa')
            return
        if not mx:
            add('mx', 'Recepción de correo (MX)', Status.TIP, 'Sin MX explícito.',
                'Puede ser intencionado; algunos emisores usarán A/AAAA como destino implícito.',
                'Publica MX si recibes correo o Null MX si no lo recibes.', SPF_DOC)
            return
        problems = []
        for value in mx[:5]:
            target = value.split()[-1].rstrip('.')
            try:
                net.dns.addresses(target)
            except ScanError:
                problems.append(target)
        add('mx', 'Recepción de correo (MX)', Status.UNKNOWN if problems or len(mx) > 5 else Status.OK,
            '\n'.join(mx), 'Resolución básica de hasta cinco MX; no se conecta a SMTP.',
            'Verifica los destinos MX y su disponibilidad con tu proveedor.', SPF_DOC)

    def check_transport():
        sts = [r for r in net.dns.records('_mta-sts.' + domain, 'TXT') if r.startswith('v=STSv1')]
        rpt = [r for r in net.dns.records('_smtp._tls.' + domain, 'TXT') if r.startswith('v=TLSRPTv1')]
        for key, name, values, doc in (
            ('mta-sts', 'MTA-STS', sts, 'https://www.rfc-editor.org/rfc/rfc8461'),
            ('tls-rpt', 'TLS-RPT', rpt, 'https://www.rfc-editor.org/rfc/rfc8460'),
        ):
            if not values:
                add(key, name, Status.TIP, 'Sin registro.', 'Protección adicional no publicada.',
                    'Consulta si tu proveedor permite activar esta protección.', doc, 'baja', 1)
                continue
            try:
                if len(values) != 1:
                    raise ScanError('Más de un registro.')
                data = tags(values[0])
                if key == 'mta-sts':
                    if data.get('v') != 'STSv1' or not re.fullmatch(r'[A-Za-z0-9]{1,32}', data.get('id', '')):
                        raise ScanError('Versión o id no válido.')
                    page = net.get(f'https://mta-sts.{domain}/.well-known/mta-sts.txt')
                    policy = page['body'].decode('utf-8', 'replace')
                    lines = {}
                    for line in policy.splitlines():
                        if ':' not in line:
                            continue
                        k, v = line.split(':', 1)
                        lines.setdefault(k.strip(), []).append(v.strip())
                    if (page['status'] != 200 or lines.get('version') != ['STSv1']
                            or lines.get('mode', [''])[0] not in {'none', 'testing', 'enforce'}
                            or not lines.get('max_age', [''])[0].isdigit()):
                        raise ScanError('Política HTTPS no válida.')
                    if lines['mode'][0] != 'none' and not lines.get('mx'):
                        raise ScanError('Política sin destinos MX.')
                    state = Status.OK if lines['mode'] == ['enforce'] else Status.TIP
                    explanation = 'Política recuperada; revisión sintáctica básica, no se prueba SMTP ni coincidencia con todos los MX.'
                else:
                    if data.get('v') != 'TLSRPTv1' or not data.get('rua'):
                        raise ScanError('Registro sin versión o destinatarios válidos.')
                    if any(not re.match(r'^(mailto:[^\s@]+@[^\s@]+|https://[^\s]+)$', uri.strip()) for uri in data['rua'].split(',')):
                        raise ScanError('Destinatario de informes inválido.')
                    state, explanation = Status.OK, 'Destinos de informes publicados; no se envían informes ni se visitan sus URLs.'
                add(key, name, state, values[0], explanation,
                    'Verifica la recepción de informes y la política con tu proveedor.', doc, 'baja', 1)
            except ScanError as exc:
                add(key, name, Status.UNKNOWN, str(exc), 'No se pudo validar completamente la configuración.',
                    'Revisa el registro y, en MTA-STS, el fichero de política HTTPS.', doc, 'baja', 1)

    checks = {'spf': check_spf, 'dmarc': check_dmarc, 'dkim': check_dkim,
              'mx': check_mx, 'transport': check_transport}
    for key, check in checks.items():
        if only and key != only:
            continue
        try:
            check()
        except ScanError as exc:
            add(key, key.upper(), Status.UNKNOWN, str(exc), 'Comprobación inconclusa.',
                'Repite la consulta; un fallo de red no demuestra ausencia de configuración.', SPF_DOC, 'informativa')
    return findings
