from unittest.mock import Mock
import ssl

import pytest

from scanners import email, tls
from scanners.core import ScanError, Status, score
from scanners.email import spf_analysis
from scanners.http import assess_headers


def network(records):
    net = Mock()
    net.dns.records.side_effect = lambda name, kind: records.get((name, kind), [])
    return net


def test_spf_counts_includes_and_rejects_cycles():
    net = network({('example.com', 'TXT'): ['v=spf1 include:mail.example.com -all'],
                   ('mail.example.com', 'TXT'): ['v=spf1 ip4:1.1.1.1 -all']})
    assert spf_analysis('example.com', net.dns)[1] == 1
    net = network({('example.com', 'TXT'): ['v=spf1 include:example.com -all']})
    with pytest.raises(ScanError, match='Ciclo'):
        spf_analysis('example.com', net.dns)


def test_spf_budget_limit():
    records = {(f'd{i}.example.com', 'TXT'): [f'v=spf1 include:d{i + 1}.example.com -all'] for i in range(12)}
    with pytest.raises(ScanError, match='10'):
        spf_analysis('d0.example.com', network(records).dns)


@pytest.mark.parametrize('record', ['v=spf1 +all', 'v=spf1 ip4:0.0.0.0/0 -all'])
def test_permissive_spf(record):
    assert spf_analysis('example.com', network({('example.com', 'TXT'): [record]}).dns)[2]


def test_spf_multiple_and_dns_timeout_are_different():
    net = network({('example.com', 'TXT'): ['v=spf1 -all', 'v=spf1 ~all']})
    assert email.run('example.com', '', net, only='spf')[0].status == Status.ERROR
    net.dns.records.side_effect = ScanError('La consulta DNS no pudo completarse')
    assert email.run('example.com', '', net, only='spf')[0].status == Status.UNKNOWN


def test_dkim_no_selector_never_claims_missing():
    finding = email.run('example.com', '', network({}), only='dkim')[0]
    assert finding.status == Status.UNKNOWN


def test_dkim_invalid_key():
    net = network({('s1._domainkey.example.com', 'TXT'): ['v=DKIM1; p=invalid!!!']})
    assert email.run('example.com', 's1', net, only='dkim')[0].status == Status.ERROR


@pytest.mark.parametrize('record,status', [('v=DMARC1; p=none', Status.TIP),
    ('v=DMARC1; p=reject', Status.OK), ('v=DMARC1; p=reject; pct=200', Status.ERROR),
    ('v=DMARC1; p=none; p=reject', Status.ERROR), ('v=DMARC1; p=reject; adkim=x', Status.ERROR)])
def test_dmarc(record, status):
    net = network({('_dmarc.example.com', 'TXT'): [record]})
    assert email.run('example.com', '', net, only='dmarc')[0].status == status


def test_no_dmarc_is_honest_about_inheritance():
    finding = email.run('sub.example.com', '', network({}), only='dmarc')[0]
    assert finding.status == Status.UNKNOWN
    assert 'heredarse' in finding.explanation


def test_http_context_and_csp_frame_equivalence():
    results = assess_headers({'Content-Type': 'text/html', 'Content-Security-Policy': "default-src 'self'; frame-ancestors 'none'", 'Strict-Transport-Security': 'max-age=0'})
    by_id = {f.id: f for f in results}
    assert by_id['http.x-frame-options'].status == Status.OK
    assert by_id['http.strict-transport-security'].status == Status.TIP
    assert all(f.status != Status.ERROR for f in results)
    json_results = {f.id: f for f in assess_headers({'content-type': 'application/json'})}
    assert json_results['http.content-security-policy'].status == Status.NA


def test_http_error_page_does_not_claim_missing_headers():
    results = assess_headers({'content-type': 'text/html'}, status=403)
    assert results[0].status == Status.UNKNOWN


def test_tls_certificate_failure_is_distinct_from_network_failure():
    net = Mock()
    net.socket.side_effect = ssl.SSLCertVerificationError('mock')
    assert tls.run('example.com', '', net)[0].status == Status.ERROR
    net.socket.side_effect = ScanError('timeout')
    findings = tls.run('example.com', '', net)
    assert findings[0].status == Status.UNKNOWN
    assert findings[-1].status == Status.UNKNOWN


def test_score_unknown_is_not_pass_and_coverage_is_visible():
    result = score([{'status': Status.OK, 'weight': 3}, {'status': Status.UNKNOWN, 'weight': 3}])
    assert result['value'] == 100
    assert result['coverage'] == 50
    assert score([{'status': Status.UNKNOWN, 'weight': 3}])['value'] is None
    assert score([{'status': Status.OK, 'weight': 3}, {'status': Status.ERROR, 'weight': 1}])['value'] == 75
