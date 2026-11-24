from scanners import dns, email, http, tls
from scanners.core import Budget, Finding, Status
from scanners.network import Network, domain_name, selector_name

TOOLS = {'all': ('dns', 'email', 'tls', 'http'), 'dns': ('dns',), 'spf': ('spf',),
         'dmarc': ('dmarc',), 'dkim': ('dkim',), 'ssl': ('tls',), 'cabeceras-http': ('http',)}


def scan_category(domain: str, selector: str, category: str) -> list[dict]:
    domain, selector = domain_name(domain), selector_name(selector)
    net = Network(Budget(seconds=35, queries=60))
    try:
        if category in {'spf', 'dmarc', 'dkim'}:
            findings = email.run(domain, selector, net, only=category)
        else:
            findings = {'dns': dns, 'email': email, 'tls': tls, 'http': http}[category].run(domain, selector, net)
        return [f.json() for f in findings]
    except Exception:
        return [Finding(category + '.unavailable', 'Comprobación incompleta', category,
            Status.UNKNOWN, 'informativa', 'Límite o fallo de la comprobación.',
            'No se dispone de evidencia suficiente.', 'No puede evaluarse esta categoría.',
            'Vuelve a intentarlo y revisa los registros operativos si persiste.').json()]
