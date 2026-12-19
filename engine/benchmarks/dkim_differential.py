"""Offline public-key parsing interoperability; no cryptographic attacks or email."""
import base64
import json
import subprocess
import sys
from unittest.mock import Mock
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from scanners.email import run

records = [[], ['v=DKIM1; p='], ['v=DKIM1; p=invalid!!!'],
           ['v=DKIM1; p='] * 2, ['v=DKIM1; p=; p='],
           ['v=DKIM2; p='], ['v=DKIM1'], ['v=DKIM1; broken; p=']]
for size in [0, 31, 32, 33]:
    encoded = base64.b64encode(bytes(size)).decode()
    for kind in ['ed25519', 'rsa', 'unknown']:
        records.append([f'v=DKIM1; k={kind}; p={encoded}'])
for bits in [1024, 2048, 3072]:
    # Only public DER is passed to the parser; ephemeral private material stays in memory.
    key = rsa.generate_private_key(public_exponent=65537, key_size=bits).public_key()
    encoded = base64.b64encode(key.public_bytes(serialization.Encoding.DER,
                              serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
    records.append([f'v=DKIM1; p={encoded}'])
    records.append([f'v=DKIM1; p={encoded[:20]} \n{encoded[20:]}'])
cases = [(selector, values) for selector in ['', 's1', 'selector.two'] for values in records]
process = subprocess.run([sys.argv[1]], input=''.join(json.dumps(c)+'\n' for c in cases),
                         text=True, capture_output=True, check=True)
rows = process.stdout.splitlines()
assert len(rows) == len(cases)
mismatches = 0
for (selector, values), row in zip(cases, rows, strict=True):
    net = Mock()
    net.dns.records.return_value = values
    expected = run('example.com', selector, net, only='dkim')[0].json()
    mismatches += json.loads(row) != expected
print(json.dumps({'cases': len(cases), 'mismatches': mismatches}))
sys.exit(bool(mismatches))
