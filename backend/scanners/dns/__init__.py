import dns.flags
import dns.message
import dns.rcode
import httpx

from scanners.core import Finding, ScanError, Status

DOC = 'https://www.rfc-editor.org/rfc/rfc1035'


def run(domain, selector, net):
    findings = []
    records = {}
    for kind in ('A', 'AAAA', 'MX', 'NS', 'TXT'):
        try:
            values = net.dns.records(domain, kind)
            records[kind] = values
            status = Status.OK if values else Status.TIP
            findings.append(Finding('dns.' + kind.lower(), f'Registros {kind}', 'dns', status, 'informativa',
                '\n'.join(values) or 'Sin registros en la respuesta.',
                f'Consulta pública de registros {kind}. Su ausencia puede ser intencionada.',
                'La configuración afecta a la disponibilidad del servicio correspondiente.',
                'Revisa estos registros con tu proveedor DNS según los servicios que utilices.', [DOC]))
        except ScanError as exc:
            findings.append(Finding('dns.' + kind.lower(), f'Registros {kind}', 'dns', Status.UNKNOWN,
                'informativa', str(exc), 'Consulta inconclusa.', 'No se puede evaluar este registro.',
                'Vuelve a intentarlo o consulta al proveedor DNS.', [DOC]))
    if 'A' in records and 'AAAA' in records:
        addresses = records['A'] + records['AAAA']
        findings.append(Finding('dns.resolution', 'Resolución del dominio', 'dns',
            Status.OK if addresses else Status.ERROR, 'alta' if not addresses else 'informativa',
            ', '.join(addresses) or 'Sin A ni AAAA.',
            'El dominio debe resolver para ofrecer una web; un dominio solo de correo puede no necesitarlo.',
            'Sin dirección no se puede conectar a la web del dominio.',
            'Configura A/AAAA si este dominio debe alojar una web.', [DOC], 3))
        from scanners.network import public_ip
        try:
            for ip in addresses:
                public_ip(ip)
        except ScanError:
            findings.append(Finding('dns.private', 'Direcciones no públicas', 'dns', Status.WARN, 'media',
                ', '.join(addresses), 'La respuesta contiene una dirección no pública. No se conectará a ella.',
                'La web podría ser inaccesible desde Internet; puede tratarse de DNS dividido intencionado.',
                'Revisa el DNS público y separa los registros internos.', [DOC], 3))
    if records.get('NS') and len(records['NS']) < 2:
        findings.append(Finding('dns.redundancy', 'Redundancia DNS', 'dns', Status.TIP, 'baja',
            '\n'.join(records['NS']), 'Solo se ha observado un servidor NS.',
            'Un fallo del proveedor podría afectar a la resolución.',
            'Consulta la redundancia real de tu proveedor DNS.', [DOC]))
    try:
        query = dns.message.make_query(domain, 'A', want_dnssec=True)
        # Fixed public endpoint, TLS-validated. AD is trusted only over authenticated DoH.
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=net.budget.query()) as client:
            with client.stream('POST', 'https://1.1.1.1/dns-query', content=query.to_wire(),
                               headers={'Content-Type': 'application/dns-message',
                                        'Accept': 'application/dns-message'}) as response:
                response.raise_for_status()
                raw = bytearray()
                for chunk in response.iter_bytes(chunk_size=4096):
                    net.budget.remaining()
                    raw.extend(chunk)
                    if len(raw) > 65535:
                        raise ScanError('Respuesta DNSSEC demasiado grande.')
        answer = dns.message.from_wire(bytes(raw))
        if not query.is_response(answer):
            raise ScanError('Respuesta DNSSEC inesperada.')
        code = answer.rcode()
        authenticated = bool(answer.flags & dns.flags.AD)
        if code == dns.rcode.SERVFAIL:
            state, detail = Status.UNKNOWN, 'SERVFAIL: podría ser DNSSEC inválido o un fallo del resolver.'
        elif code not in (dns.rcode.NOERROR, dns.rcode.NXDOMAIN):
            state, detail = Status.UNKNOWN, 'El resolver no pudo determinar el estado.'
        else:
            state = Status.OK if authenticated else Status.TIP
            detail = 'AD=1: validación del resolver confirmada.' if authenticated else 'AD=0: respuesta no autenticada por DNSSEC.'
        findings.append(Finding('dns.dnssec', 'DNSSEC', 'dns', state, 'informativa', detail,
            'Se consulta un resolver validador (Cloudflare) por HTTPS; no es una validación local de la cadena.',
            'DNSSEC ayuda a detectar alteraciones de respuestas DNS; no cifra las consultas.',
            'Activa DNSSEC con tu proveedor y registra el DS correcto en el registrador.',
            ['https://www.rfc-editor.org/rfc/rfc4033'], 3))
    except Exception:
        # Detailed network exception strings must never be exposed.
        findings.append(Finding('dns.dnssec', 'DNSSEC', 'dns', Status.UNKNOWN, 'informativa',
            'No fue posible consultar el resolver validador por DoH.', 'Estado no determinado.',
            'No se puede afirmar si DNSSEC está activo o es válido.',
            'Repite la comprobación y revisa DNSSEC con tu proveedor.',
            ['https://www.rfc-editor.org/rfc/rfc4033'], 3))
    return findings
