"""Create local secrets once; never print their values or overwrite existing config."""
import os
import secrets
from pathlib import Path
path = Path(__file__).resolve().parents[1] / '.env'
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as stream:
    for key in ('DJANGO_SECRET_KEY', 'POSTGRES_PASSWORD', 'POSTGRES_BOOTSTRAP_PASSWORD', 'SCANNER_TOKEN'):
        stream.write(f'{key}={secrets.token_hex(32)}\n')
    stream.write('ALLOWED_HOSTS=localhost,127.0.0.1\n')
print('Configuración local creada (permisos 0600).')
