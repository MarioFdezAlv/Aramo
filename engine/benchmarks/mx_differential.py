"""Offline comparison of complete MX findings, including partial resolution."""
import json
import subprocess
import sys
from unittest.mock import Mock
from scanners.email import run
from scanners.core import ScanError

records = [[], ['0 .'], ['10 .'], ['0 .', '10 mail.example.com.'],
           ['0 .', '0 .'], ['10 mail.example.com.']]
records += [[f'{i * 10} mx{i}.example.com.' for i in range(count)] for count in range(1, 9)]
cases = [(values, resolved) for values in records for resolved in (True, False)]
process = subprocess.run([sys.argv[1]], input=''.join(json.dumps(c)+'\n' for c in cases),
                         text=True, capture_output=True, check=True)
rows = process.stdout.splitlines()
assert len(rows) == len(cases)
mismatches = []
for (values, resolved), row in zip(cases, rows, strict=True):
    net = Mock()
    net.dns.records.return_value = values
    if not resolved:
        net.dns.addresses.side_effect = ScanError('fixture')
    expected = run('example.com', '', net, only='mx')[0].json()
    if json.loads(row) != expected:
        mismatches.append([values, resolved])
print(json.dumps({'cases': len(cases), 'mismatches': len(mismatches), 'examples': mismatches[:5]}))
sys.exit(bool(mismatches))
