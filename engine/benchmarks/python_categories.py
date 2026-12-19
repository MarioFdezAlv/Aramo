"""Offline category corpus. Mocks are scoped here, never in the production scanner."""
import json
import ssl
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import dns.flags
import dns.message
import dns.rcode
import httpx
from scanners import dns as scanner_dns, email, tls
from scanners.core import Budget, ScanError, score


class Records:
    def __init__(self, values, failure=False):
        self.values, self.failure = values, failure

    def records(self, host, kind):
        if self.failure:
            raise ScanError('La consulta DNS no pudo completarse; no equivale a registro ausente.')
        return self.values.get((host, kind), [])

    def addresses(self, host):
        values = self.records(host, 'A')
        if not values:
            raise ScanError('Sin direcciones públicas.')
        return values


def packed(findings):
    values = [f.json() for f in findings]
    return {'findings': values, 'score': score(values)}


def baseline():
    result = {}
    original_client = httpx.Client
    for name, addresses, mode in [
        ('authenticated', ['1.1.1.1'], 'ad'),
        ('unsigned', ['1.1.1.1'], 'unsigned'),
        ('servfail', [], 'servfail'),
        ('private', ['127.0.0.1'], 'unsigned'),
        ('network_unknown', [], 'failure'),
    ]:
        net = SimpleNamespace(dns=Records({('example.com', 'A'): addresses}, mode == 'failure'), budget=Budget())
        def handler(request):
            if mode == 'failure':
                raise httpx.ConnectError('fixture')
            answer = dns.message.make_response(dns.message.from_wire(request.content))
            if mode == 'ad':
                answer.flags |= dns.flags.AD
            if mode == 'servfail':
                answer.set_rcode(dns.rcode.SERVFAIL)
            return httpx.Response(200, stream=httpx.ByteStream(answer.to_wire()))
        with patch('scanners.dns.httpx.Client', lambda **kw: original_client(transport=httpx.MockTransport(handler), **kw)):
            result['dns_' + name] = packed(scanner_dns.run('example.com', '', net))

    for name, records, selector, failure in [
        ('absent', {}, '', False),
        ('strict', {('example.com', 'TXT'): ['v=spf1 -all'],
                    ('_dmarc.example.com', 'TXT'): ['v=DMARC1; p=reject'],
                    ('example.com', 'MX'): ['0 .']}, '', False),
        ('invalid', {('example.com', 'TXT'): ['v=spf1 +all', 'v=spf1 -all'],
                     ('_dmarc.example.com', 'TXT'): ['v=DMARC1; p=reject; pct=101'],
                     ('s1._domainkey.example.com', 'TXT'): ['v=DKIM1; p=invalid!!!']}, 's1', False),
        ('network_unknown', {}, 's1', True),
    ]:
        net = SimpleNamespace(dns=Records(records, failure))
        result['email_' + name] = packed(email.run('example.com', selector, net))

    for name, failure, expiry in [
        ('valid', None, 90), ('expiring', None, 20),
        ('untrusted', ssl.SSLCertVerificationError('fixture'), 0),
        ('network_unknown', ScanError('fixture'), 0),
    ]:
        net = MagicMock()
        if failure:
            net.socket.side_effect = failure
        context = MagicMock()
        connection = context.wrap_socket.return_value.__enter__.return_value
        connection.version.return_value = 'TLSv1.3'
        cert = MagicMock()
        cert.issuer.rfc4514_string.return_value = 'CN=fixture'
        from datetime import timedelta
        fixed = datetime(2026, 1, 1, tzinfo=timezone.utc)
        cert.not_valid_after_utc = fixed + timedelta(days=expiry)
        with patch('scanners.tls.ssl.create_default_context', return_value=context), \
             patch('scanners.tls.x509.load_der_x509_certificate', return_value=cert), \
             patch('scanners.tls.datetime') as clock:
            clock.now.return_value = fixed
            result['tls_' + name] = packed(tls.run('example.com', '', net))
    return {'schema_version': 1, 'scope': 'python_categories_offline_mocked_transport', 'cases': result}


if __name__ == '__main__':
    print(json.dumps(baseline(), ensure_ascii=False, indent=2))
