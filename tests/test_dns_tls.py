from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, Mock

import dns.flags
import dns.message
import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from scanners import dns as scanner_dns, tls
from scanners.core import Budget, Status
from scanners.email import spf_analysis
from scanners.core import ScanError


@pytest.mark.parametrize('authenticated,expected', [(True, Status.OK), (False, Status.TIP)])
def test_dnssec_uses_authenticated_doh_response(monkeypatch, authenticated, expected):
    net = Mock()
    net.budget = Budget()
    net.dns.records.side_effect = lambda host, kind: ['1.1.1.1'] if kind == 'A' else []
    client = httpx.Client
    def handler(request):
        assert str(request.url) == 'https://1.1.1.1/dns-query'
        query = dns.message.from_wire(request.content)
        assert query.ednsflags & dns.flags.DO
        answer = dns.message.make_response(query)
        if authenticated:
            answer.flags |= dns.flags.AD
        return httpx.Response(200, stream=httpx.ByteStream(answer.to_wire()))
    monkeypatch.setattr('scanners.dns.httpx.Client', lambda **kw: client(transport=httpx.MockTransport(handler), **kw))
    results = scanner_dns.run('example.com', '', net)
    assert next(f for f in results if f.id == 'dns.dnssec').status == expected


def test_tls_valid_certificate_expiry_and_versions(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'example.com')])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(1).not_valid_before(datetime.now(timezone.utc) - timedelta(days=1))
            .not_valid_after(datetime.now(timezone.utc) + timedelta(days=20)).sign(key, hashes.SHA256()))
    context = MagicMock()
    connection = context.wrap_socket.return_value.__enter__.return_value
    connection.getpeercert.return_value = cert.public_bytes(serialization.Encoding.DER)
    connection.version.return_value = 'TLSv1.3'
    monkeypatch.setattr('scanners.tls.ssl.create_default_context', lambda: context)
    net = MagicMock()
    results = {f.id: f for f in tls.run('example.com', '', net)}
    assert results['tls.certificate'].status == Status.OK
    assert results['tls.expiry'].status == Status.WARN
    assert results['tls.version.1.2'].status == Status.OK
    assert results['tls.legacy'].status == Status.UNKNOWN
    for call in context.wrap_socket.call_args_list:
        assert call.kwargs['server_hostname'] == 'example.com'


@pytest.mark.parametrize('record', ['v=spf1 exists -all', 'v=spf1 a/99 -all', 'v=spf1 mx//999 -all',
    'v=spf1 -all nonsense', 'v=spf1 ++all', 'v=spf1 ip6:1.1.1.1 -all'])
def test_spf_bad_syntax_is_not_a_pass(record):
    dns_mock = Mock()
    dns_mock.records.return_value = [record]
    with pytest.raises(ScanError):
        spf_analysis('example.com', dns_mock)
