from unittest.mock import Mock
import pytest
from scanners.core import ScanError
from scanners.email import spf_analysis, spf_dns_name
from scanners.network import domain_name


def test_spf_include_allows_dns_underscores_without_relaxing_web_hosts():
    records = {'example.com': ['v=spf1 include:_spf.example.com -all'],
               '_spf.example.com': ['v=spf1 ip4:192.0.2.0/24 -all']}
    resolver = Mock()
    resolver.records.side_effect = lambda name, kind: records[name]
    assert spf_analysis('example.com', resolver)[1:] == (1, [], [])
    with pytest.raises(ScanError):
        domain_name('_spf.example.com')


@pytest.mark.parametrize('name', ['https://example.com', '127.0.0.1', '_spf.local',
                                  'bad..example.com', 'x'*64 + '.example.com'])
def test_spf_dns_names_keep_validation(name):
    with pytest.raises(ScanError):
        spf_dns_name(name)
