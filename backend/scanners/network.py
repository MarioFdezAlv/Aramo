"""Validate once and connect to that exact IP. Never resolve again in the transport."""
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit

import dns.exception
import dns.resolver
import httpx

from .core import Budget, ScanError

DENIED_V6 = tuple(ipaddress.ip_network(n) for n in (
    '64:ff9b::/96', '64:ff9b:1::/48', '2002::/16', '2001::/32', '::ffff:0:0/96',
))


def domain_name(value: str) -> str:
    if not isinstance(value, str) or len(value) > 253:
        raise ScanError('Introduce un dominio, sin URL, puerto ni ruta.')
    value = value.strip().rstrip('.').lower()
    try:
        value = value.encode('idna').decode('ascii')
    except UnicodeError:
        raise ScanError('Dominio no válido.') from None
    labels = value.split('.')
    if len(value) > 253 or len(labels) < 2 or not re.fullmatch(r'[a-z]{2,63}|xn--[a-z0-9-]+', labels[-1]):
        raise ScanError('Se necesita un nombre de dominio público, no una dirección IP.')
    if any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in labels):
        raise ScanError('Dominio no válido.')
    if labels[-1] in {'local', 'localhost', 'internal', 'test', 'invalid', 'onion'}:
        raise ScanError('Los dominios internos no están permitidos.')
    return value


def selector_name(value: str) -> str:
    if not isinstance(value, str):
        raise ScanError('Selector DKIM no válido.')
    if not value:
        return ''
    if len(value) > 100 or any(not re.fullmatch(r'[A-Za-z0-9_-]{1,63}', s) for s in value.split('.')):
        raise ScanError('Selector DKIM no válido.')
    return value


def public_ip(value: str) -> str:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        raise ScanError('Dirección IP no válida.') from None
    if (not ip.is_global or ip.is_multicast or ip.is_reserved
            or (ip.version == 6 and any(ip in block for block in DENIED_V6))):
        raise ScanError('Destino bloqueado: solo se permiten direcciones públicas.')
    return str(ip)


class DNS:
    def __init__(self, budget: Budget):
        self.budget = budget
        self.resolver = dns.resolver.Resolver(configure=False)
        self.resolver.nameservers = ['1.1.1.1', '1.0.0.1']

    def records(self, name: str, kind: str) -> list[str]:
        timeout = self.budget.query()
        try:
            answer = self.resolver.resolve(name, kind, lifetime=timeout, search=False)
            if len(answer) > 32:
                raise ScanError('Demasiados registros DNS para esta comprobación de bajo impacto.')
            if kind == 'TXT':
                return [b''.join(r.strings).decode('utf-8', 'replace')[:4096] for r in answer][:32]
            return [r.to_text()[:4096] for r in answer][:32]
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            return []
        except dns.exception.DNSException:
            raise ScanError('La consulta DNS no pudo completarse; no equivale a registro ausente.') from None

    def addresses(self, name: str) -> list[str]:
        host = domain_name(name)
        addresses = self.records(host, 'A') + self.records(host, 'AAAA')
        if not addresses:
            raise ScanError('No se encontraron direcciones A/AAAA para el dominio.')
        # Reject the ENTIRE answer if any record points inside, not just the selected IP.
        return [public_ip(a) for a in addresses]


class Network:
    def __init__(self, budget: Budget | None = None):
        self.budget = budget or Budget()
        self.dns = DNS(self.budget)

    def socket(self, host: str, port: int = 443) -> socket.socket:
        if port != 443:
            raise ScanError('Puerto TLS no permitido.')
        addresses = self.dns.addresses(host)
        for address in addresses[:2]:
            sock = socket.socket(socket.AF_INET6 if ':' in address else socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.budget.remaining())
            try:
                sock.connect((address, port))  # literal, validated IP; no second DNS lookup
                if public_ip(sock.getpeername()[0]) != address:
                    raise ScanError('El destino efectivo no coincide con el validado.')
                return sock
            except OSError:
                sock.close()
            except Exception:
                sock.close()
                raise
        raise ScanError('No se pudo establecer la conexión TLS.')

    def get(self, url: str, max_redirects: int = 3) -> dict:
        chain: list[dict] = []
        for _ in range(max_redirects + 1):
            parsed = urlsplit(url)
            if (parsed.scheme not in {'http', 'https'} or parsed.username is not None
                    or parsed.password is not None or parsed.fragment or len(url) > 2048):
                raise ScanError('URL o redirección no permitida.')
            try:
                port = parsed.port
            except ValueError:
                raise ScanError('Puerto no válido.') from None
            expected = 443 if parsed.scheme == 'https' else 80
            if port not in (None, expected):
                raise ScanError('Solo se permiten los puertos HTTP/HTTPS estándar.')
            host = domain_name(parsed.hostname or '')
            addresses = self.dns.addresses(host)
            # HTTPX connects to the validated literal; SNI & hostname verification retain the domain.
            address = addresses[0]
            authority = f'[{address}]' if ':' in address else address
            target = f'{parsed.scheme}://{authority}{parsed.path or "/"}'
            if parsed.query:
                target += '?' + parsed.query
            try:
                with httpx.Client(trust_env=False, follow_redirects=False, timeout=self.budget.remaining()) as client:
                    with client.stream('GET', target, headers={'Host': host, 'Accept-Encoding': 'identity',
                            'User-Agent': 'ClaroAudit/0.1 (low-impact security checks)'},
                            extensions={'sni_hostname': host}) as response:
                        headers = dict(response.headers)
                        if sum(len(k) + len(v) for k, v in headers.items()) > 32768:
                            raise ScanError('Cabeceras demasiado grandes.')
                        chain.append({'url': url, 'status': response.status_code})
                        if response.status_code in {301, 302, 303, 307, 308}:
                            location = headers.get('location', '')
                            if not location:
                                raise ScanError('Redirección sin destino.')
                            url = urljoin(url, location)
                            continue
                        body = bytearray()
                        for chunk in response.iter_raw(chunk_size=8192):
                            self.budget.remaining()
                            body.extend(chunk)
                            if len(body) > 65536:
                                # We inspect headers, not the full site; intentionally truncate.
                                del body[65536:]
                                break
                        return {'url': url, 'status': response.status_code, 'headers': headers,
                                'body': bytes(body), 'chain': chain, 'ip': address}
            except httpx.HTTPError:
                raise ScanError('Petición HTTP fallida o certificado no verificable.') from None
        raise ScanError('Demasiadas redirecciones.')
