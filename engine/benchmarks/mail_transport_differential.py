"""Offline complete-finding comparison for MTA-STS and TLS-RPT."""
import itertools
import json
import subprocess
import sys
from unittest.mock import Mock
from scanners.email import run
from scanners.core import ScanError

cases = []
for sts, rpt, mode, status in itertools.product(
    [[], ['v=STSv1; id=abc'], ['v=STSv1; id=bad-'], ['v=STSv1; id=a'] * 2,
     ['v=STSv1; id=a; id=b']],
    [[], ['v=TLSRPTv1; rua=mailto:a@example.com'], ['v=TLSRPTv1; rua=https://example.com'],
     ['v=TLSRPTv1; rua=bad'], ['v=TLSRPTv1; rua=']],
    ['none', 'testing', 'enforce', 'bad'],
    [200, 404],
):
    cases.append(dict(sts=sts, rpt=rpt, status=status,
                      body=f'version: STSv1\nmode: {mode}\nmax_age: 86400\nmx: *.example.com\n',
                      error=None))
cases += [dict(sts=['v=STSv1; id=abc'], rpt=[], status=200, body=body, error=error)
          for body, error in [
              ('version: STSv1\nmode: enforce\nmax_age: 1', None),
              ('version: STSv1\nmode: enforce\nmode: testing\nmax_age: 1\nmx: x', None),
              ('', 'fixture timeout')]]
process = subprocess.run([sys.argv[1]], input=''.join(json.dumps(c)+'\n' for c in cases),
                         text=True, capture_output=True, check=True)
rows = process.stdout.splitlines()
assert len(rows) == len(cases)
mismatches = []
for case, row in zip(cases, rows, strict=True):
    net = Mock()
    net.dns.records.side_effect = lambda name, kind: case['sts'] if name.startswith('_mta-sts.') else case['rpt']
    if case['error']:
        net.get.side_effect = ScanError(case['error'])
    else:
        net.get.return_value = {'status': case['status'], 'body': case['body'].encode()}
    expected = [f.json() for f in run('example.com', '', net, only='transport')]
    if json.loads(row) != expected:
        mismatches.append(case)
print(json.dumps({'cases': len(cases), 'mismatches': len(mismatches), 'examples': mismatches[:3]}))
sys.exit(bool(mismatches))
