from unittest.mock import Mock

import httpx
import pytest

from scanners.core import Budget, ScanError
from scanners.network import DNS, Network, domain_name, public_ip, selector_name


@pytest.mark.parametrize('value', ['localhost', '127.0.0.1', '2130706433', '0x7f000001', 'http://example.com',
    'example.com:80', 'example.com/path', 'example.com@localhost', 'x.internal', 'x.local',
    'example.com\nHost: localhost', '[::1]', 'foo..com', '-foo.com', 'a' * 64 + '.com'])
def test_reject_domain(value):
    with pytest.raises(ScanError):
        domain_name(value)


def test_idn_and_selector():
    assert domain_name('  MAÑANA.es. ') == 'xn--maana-pta.es'
    assert selector_name('selector1.eu') == 'selector1.eu'
    with pytest.raises(ScanError):
        selector_name('foo/../../secret')


@pytest.mark.parametrize('value', ['127.0.0.1', '10.0.0.1', '172.16.0.1', '192.168.1.1',
    '169.254.169.254', '100.100.100.200', '0.0.0.0', '224.0.0.1', '255.255.255.255',
    '::1', '::', 'fc00::1', 'fe80::1', '::ffff:127.0.0.1', '64:ff9b::a00:1',
    '64:ff9b:1::1', '2002:7f00:1::', '2001:0::1', 'ff02::1', '192.0.2.1'])
def test_reject_nonpublic_and_translation_addresses(value):
    with pytest.raises(ScanError):
        public_ip(value)


def test_public_addresses():
    assert public_ip('1.1.1.1') == '1.1.1.1'
    assert public_ip('2606:4700:4700::1111') == '2606:4700:4700::1111'


def test_reject_mixed_dns_answer(monkeypatch):
    dns = DNS(Budget())
    monkeypatch.setattr(dns, 'records', lambda host, kind: ['1.1.1.1', '127.0.0.1'] if kind == 'A' else [])
    with pytest.raises(ScanError):
        dns.addresses('example.com')


def mock_network(monkeypatch, handler):
    net = Network()
    monkeypatch.setattr(net.dns, 'records', lambda host, kind: ['1.1.1.1'] if kind == 'A' else [])
    client = httpx.Client
    monkeypatch.setattr('scanners.network.httpx.Client', lambda **kwargs:
        client(transport=httpx.MockTransport(handler), **kwargs))
    return net


def test_ip_pinning_retains_host_sni_and_disables_proxy(monkeypatch):
    seen = []
    def handler(request):
        seen.append(request)
        return httpx.Response(200, headers={'content-type': 'text/html'}, stream=httpx.ByteStream(b'ok'))
    net = mock_network(monkeypatch, handler)
    result = net.get('https://example.com/')
    assert result['status'] == 200
    assert str(seen[0].url) == 'https://1.1.1.1/'
    assert seen[0].headers['host'] == 'example.com'
    assert seen[0].extensions['sni_hostname'] == 'example.com'


@pytest.mark.parametrize('destination', ['http://127.0.0.1/', 'http://169.254.169.254/latest/meta-data/',
    'http://[::1]/', 'http://example.com:22/', 'file:///etc/passwd', 'https://user:pass@example.com'])
def test_redirects_cannot_reach_internal_or_special_targets(monkeypatch, destination):
    seen = []
    def handler(request):
        seen.append(request)
        return httpx.Response(302, headers={'location': destination})
    net = mock_network(monkeypatch, handler)
    with pytest.raises(ScanError):
        net.get('https://example.com')
    assert len(seen) == 1


def test_rebinding_on_redirect_is_blocked(monkeypatch):
    net = mock_network(monkeypatch, lambda request: httpx.Response(302, headers={'location': '/next'}))
    answers = iter([['1.1.1.1'], [], ['127.0.0.1'], []])
    monkeypatch.setattr(net.dns, 'records', lambda *_: next(answers))
    with pytest.raises(ScanError, match='bloqueado'):
        net.get('https://example.com')


def test_bounded_redirects_and_body(monkeypatch):
    net = mock_network(monkeypatch, lambda request: httpx.Response(302, headers={'location': '/again'}))
    with pytest.raises(ScanError, match='Demasiadas'):
        net.get('https://example.com')


def test_response_size_is_capped(monkeypatch):
    class Stream(httpx.SyncByteStream):
        def __iter__(self):
            for _ in range(100):
                yield b'x' * 8192
    net = mock_network(monkeypatch, lambda request: httpx.Response(200, stream=Stream()))
    assert len(net.get('https://example.com')['body']) == 65536


def test_budget_exhaustion():
    with pytest.raises(ScanError):
        Budget(seconds=-1).remaining()
    budget = Budget(queries=1)
    budget.query()
    with pytest.raises(ScanError):
        budget.query()


def test_socket_checks_effective_peer(monkeypatch):
    net = Network()
    monkeypatch.setattr(net.dns, 'addresses', lambda _: ['1.1.1.1'])
    sock = Mock()
    sock.getpeername.return_value = ('127.0.0.1', 443)
    monkeypatch.setattr('scanners.network.socket.socket', lambda *_: sock)
    with pytest.raises(ScanError):
        net.socket('example.com')
    sock.close.assert_called_once()
