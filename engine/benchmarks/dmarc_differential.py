"""Offline deterministic comparison of complete DMARC findings."""
import itertools
import json
import subprocess
import sys
from unittest.mock import Mock
from scanners.email import run

cases = [[], ['unrelated'], ['v=DMARC1; p=reject'] * 2]
for policy, pct, alignment, uri in itertools.product(
    ['none', 'quarantine', 'reject', 'bad'],
    ['0', '50', '100', '101', '-1', '', '000000000000000000000100'],
    ['r', 's', 'bad'],
    ['mailto:reports@example.com', 'https://example.com', 'mailto:a@example.com!10m'],
):
    cases.append([f'v=DMARC1; p={policy}; pct={pct}; adkim={alignment}; rua={uri}'])
cases += [[record] for record in [
    'v=DMARC1; p=reject; p=none', 'v=DMARC1; x=1; p=reject',
    'v=DMARC1; p=reject; bad', 'v=DMARC1; p=reject; aspf=bad',
    'v=DMARC1; p=reject; sp=bad', 'v=DMARC1; p=reject; ruf=',
]]
process = subprocess.run([sys.argv[1]], input=''.join(json.dumps(c)+'\n' for c in cases),
                         text=True, capture_output=True, check=True)
rows = process.stdout.splitlines()
assert len(rows) == len(cases)
mismatches = []
for case, row in zip(cases, rows, strict=True):
    net = Mock()
    net.dns.records.return_value = case
    expected = run('example.com', '', net, only='dmarc')[0].json()
    if json.loads(row) != expected:
        mismatches.append(case)
print(json.dumps({'cases': len(cases), 'mismatches': len(mismatches), 'examples': mismatches[:5]}))
sys.exit(bool(mismatches))
