"""Deterministic differential HTTP rules test; no network or private input."""
import itertools
import json
import subprocess
import sys
from scanners.http import assess_headers

cases = []
for mime, hsts, csp, status in itertools.product(
    ['text/html', 'application/json', 'TEXT/HTML', ''],
    ['', 'max-age=0', 'max-age=1', 'max-age=0; max-age=100', 'max-age=1; max-age=0',
     'MAX-AGE = 31536000; includeSubDomains', 'max-age=-1', 'max-age=abc'],
    ['', "default-src 'self'", "script-src 'unsafe-inline'", "frame-ancestors 'none'",
     "default-src *", "default-src 'self'; default-src *"],
    [200, 301, 403, 500],
):
    cases.append({'headers': {'content-type': mime, 'strict-transport-security': hsts,
                             'content-security-policy': csp}, 'status': status})
process = subprocess.run([sys.argv[1]], input=''.join(json.dumps(c)+'\n' for c in cases),
                         text=True, capture_output=True, check=True)
rows = process.stdout.splitlines()
assert len(rows) == len(cases)
mismatches = []
for case, row in zip(cases, rows, strict=True):
    expected = [f.json() for f in assess_headers(case['headers'], case['status'])]
    actual = json.loads(row)
    if actual != expected:
        mismatches.append(case)
print(json.dumps({'cases': len(cases), 'mismatches': len(mismatches),
                  'examples': mismatches[:5]}, ensure_ascii=False))
sys.exit(bool(mismatches))
