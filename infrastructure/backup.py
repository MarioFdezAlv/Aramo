#!/usr/bin/env python3
"""Create a private database archive; optionally prove restoration in isolation.

Uses the caller's COMPOSE_FILE/COMPOSE_PROJECT_NAME. Never restores over live data.
"""
import argparse
import os
from pathlib import Path
import subprocess
import time
import uuid


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--verify', action='store_true', help='Restore into a temporary, networkless PostgreSQL')
    args = parser.parse_args()
    os.umask(0o077)
    args.destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.destination.exists():
        raise FileExistsError('La copia de destino ya existe; no se sobrescribe.')
    # A failed dump remains clearly marked .partial, never a valid archive name.
    partial = args.destination.with_name(args.destination.name + '.partial')
    with partial.open('xb') as output:
        run('docker', 'compose', 'exec', '-T', 'db', 'sh', '-c',
            'PGPASSWORD="$APP_DB_PASSWORD" pg_dump -U auditor -d auditor --format=custom', stdout=output)
    os.link(partial, args.destination)  # Exclusive atomic publication on the same filesystem.
    partial.unlink()
    if not args.verify:
        print('Archivo creado. Restauración NO verificada.')
        return
    name = 'aramo-restore-check-' + uuid.uuid4().hex
    started = False
    try:
        run('docker', 'run', '-d', '--name', name, '--network', 'none',
            '--tmpfs', '/var/lib/postgresql/data', '-e', 'POSTGRES_HOST_AUTH_METHOD=trust',
            '-e', 'POSTGRES_DB=restorecheck', 'postgres:17-alpine', stdout=subprocess.DEVNULL)
        started = True
        for _ in range(40):
            ready = subprocess.run(['docker', 'exec', name, 'pg_isready', '-U', 'postgres'],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if ready.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError('La base de restauración no arrancó')
        with args.destination.open('rb') as source:
            run('docker', 'exec', '-i', name, 'pg_restore', '-U', 'postgres', '-d', 'restorecheck',
                '--no-owner', '--no-privileges', '--exit-on-error', stdin=source)
        run('docker', 'exec', name, 'psql', '-U', 'postgres', '-d', 'restorecheck', '-v', 'ON_ERROR_STOP=1',
            '-c', 'SELECT count(*) FROM django_migrations;', stdout=subprocess.DEVNULL)
        print('Archivo creado y restaurado correctamente en una base aislada. Base activa sin modificar.')
    finally:
        if started:
            run('docker', 'rm', '-f', name, stdout=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
