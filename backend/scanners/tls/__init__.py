from datetime import datetime, timezone
import ssl

from cryptography import x509

from scanners.core import Finding, ScanError, Status

DOC = 'https://docs.python.org/3/library/ssl.html'


def run(domain, selector, net):
    findings = []

    def add(key, title, state, evidence, explanation, recommendation, weight=3):
        findings.append(Finding('tls.' + key, title, 'tls', state,
            'alta' if state == Status.ERROR else 'informativa', evidence, explanation,
            'Los errores TLS pueden impedir el acceso seguro o dejar sin autenticar al servidor.',
            recommendation, [DOC], weight))

    context = ssl.create_default_context()
    try:
        with net.socket(domain) as raw:
            with context.wrap_socket(raw, server_hostname=domain) as conn:
                cert = x509.load_der_x509_certificate(conn.getpeercert(binary_form=True))
                version = conn.version()
        add('certificate', 'Certificado, confianza y dominio', Status.OK,
            f'Emisor: {cert.issuer.rfc4514_string()}; negociado: {version}.',
            'La biblioteca TLS verificó la cadena contra el almacén de confianza y la coincidencia del nombre. No se comprueba revocación OCSP/CRL.',
            'Mantén la renovación automática y la cadena completa.')
        days = (cert.not_valid_after_utc - datetime.now(timezone.utc)).days
        add('expiry', 'Caducidad del certificado', Status.WARN if days < 30 else Status.OK,
            f'Caduca: {cert.not_valid_after_utc.isoformat()}; días restantes: {days}.',
            'El certificado está dentro de su periodo de validez.',
            'Renueva antes de la fecha indicada y revisa la automatización.', 2)
    except ssl.SSLCertVerificationError:
        add('certificate', 'Certificado, confianza y dominio', Status.ERROR,
            'La validación TLS del certificado ha fallado.',
            'Puede deberse a caducidad, nombre incorrecto o cadena no confiable. No se desactiva la validación para obtener más datos.',
            'Revisa el certificado, el nombre del dominio y la cadena intermedia.')
    except (OSError, ScanError):
        add('certificate', 'Certificado TLS', Status.UNKNOWN, 'No se pudo completar la conexión.',
            'Un fallo de red no demuestra que el sitio carezca de certificado.',
            'Comprueba la disponibilidad de HTTPS y vuelve a intentarlo.')
    for name, version in (('1.2', ssl.TLSVersion.TLSv1_2), ('1.3', ssl.TLSVersion.TLSv1_3)):
        try:
            ctx = ssl.create_default_context()
            ctx.minimum_version = ctx.maximum_version = version
            with net.socket(domain) as raw:
                with ctx.wrap_socket(raw, server_hostname=domain):
                    pass
            state, detail = Status.OK, f'TLS {name} negociado con validación del certificado.'
        except (OSError, ScanError):
            state, detail = Status.UNKNOWN, f'No se pudo negociar TLS {name}; no demuestra por sí solo que esté deshabilitado.'
        add('version.' + name, 'TLS ' + name, state, detail,
            'Se realiza una conexión ordinaria por versión, sin enumeración masiva de cifrados.',
            'Mantén TLS 1.2/1.3 según la compatibilidad necesaria.', 1)
    add('legacy', 'TLS 1.0 y 1.1', Status.UNKNOWN,
        'No se habilitan protocolos obsoletos en la biblioteca local para sondearlos.',
        'No se puede afirmar que el servidor los tenga deshabilitados.',
        'Confirma en tu servidor que TLS 1.0/1.1 están desactivados.', 1)
    return findings
