"""Offline static SPF parity; not a message evaluator."""
import itertools
import json
import subprocess
import sys
from unittest.mock import Mock
from scanners.email import spf_analysis
from scanners.core import ScanError

cases = []
for term, ending in itertools.product(
    ['a', 'mx', 'ptr', 'exists:a.example.com', 'include:_spf.example.com',
     'include:%{d}', 'ip4:192.0.2.1/24', 'ip4:0.0.0.0/0', 'ip6:2001:db8::/32',
     'a/99', 'mx//999', 'exists', 'nonsense', '++all', 'redirect=_spf.example.com',
     'exp=explain.example.com', 'ip6:1.1.1.1', 'include:host.local', 'a:example.com/24//64'],
    ['-all', '~all', '?all', '+all', 'all'],
):
    cases.append({'example.com': [f'v=spf1 {term} {ending}'],
                  '_spf.example.com': ['v=spf1 -all']})
cases += [{'example.com': [record]} for record in
          ['v=spf1 -all nonsense', 'v=SPF1 -all', 'v=spf1 -all exp=a.example.com exp=b.example.com',
           'v=spf1 exp=a.example.com exp=b.example.com', 'v=spf1 include:example.com -all']]
for count in range(1, 13):
    records = {'example.com': ['v=spf1 include:d0.example.com -all']}
    for i in range(count):
        records[f'd{i}.example.com'] = [f'v=spf1 include:d{i+1}.example.com -all']
    records[f'd{count}.example.com'] = ['v=spf1 -all']
    cases.append(records)
process = subprocess.run([sys.argv[1]], input=''.join(json.dumps(c)+'\n' for c in cases),
                         text=True, capture_output=True, check=True)
rows = process.stdout.splitlines()
assert len(rows) == len(cases)
mismatches = []
for case, row in zip(cases, rows, strict=True):
    dns = Mock()
    dns.records.side_effect = lambda name, kind: case.get(name, [])
    try:
        expected = {'ok': json.loads(json.dumps(spf_analysis('example.com', dns)))}
    except ScanError as error:
        expected = {'error': str(error)}
    if json.loads(row) != expected:
        mismatches.append({'input': case, 'expected': expected, 'actual': json.loads(row)})
print(json.dumps({'cases': len(cases), 'mismatches': len(mismatches), 'examples': mismatches[:3]}))
sys.exit(bool(mismatches))
