"""Offline production HTTP scanner baseline; not a network/performance benchmark.

Print deterministic findings from controlled transport responses. Never performs I/O.
"""
import json
from scanners.core import ScanError, score
from scanners.http import run

CASES = {
    'html_missing': ({'content-type': 'text/html'}, 200, False, False),
    'html_hardened': ({'Content-Type': 'text/html', 'Strict-Transport-Security': 'max-age=31536000',
        'Content-Security-Policy': "default-src 'self'; frame-ancestors 'none'",
        'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer',
        'Permissions-Policy': 'camera=()'}, 200, False, False),
    'json': ({'content-type': 'application/json'}, 200, False, False),
    'forbidden': ({'content-type': 'text/html', 'server': 'fixture'}, 403, False, False),
    'downgrade': ({}, 200, True, False),
    'network_unknown': ({}, 200, False, True),
}

class FixtureNetwork:
    def __init__(self, case):
        self.headers, self.status, self.downgrade, self.fail = case

    def get(self, url):
        if self.fail:
            raise ScanError('Tiempo máximo de comprobación agotado.')
        destination = ('http' if self.downgrade else 'https') + '://example.com'
        return {'url': destination, 'status': self.status, 'headers': self.headers,
                'chain': [{'url': url, 'status': self.status}] if url == destination else
                    [{'url': url, 'status': 301}, {'url': destination, 'status': self.status}]}


def baseline():
    cases = {}
    for name, case in CASES.items():
        findings = [finding.json() for finding in run('example.com', '', FixtureNetwork(case))]
        cases[name] = {'findings': findings, 'score': score(findings)}
    return {'schema_version': 1, 'scope': 'python_http_scanner_offline', 'cases': cases}


if __name__ == '__main__':
    print(json.dumps(baseline(), ensure_ascii=False, indent=2))
