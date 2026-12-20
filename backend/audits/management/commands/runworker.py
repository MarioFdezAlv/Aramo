from datetime import timedelta
import time

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

from audits.models import Audit
from audits.worker_health import beat
from monitoring.service import record
from scanners.core import score
from scanners.engine import TOOLS


def execute(audit, on_progress=None):
    audit.state, audit.started_at = 'running', timezone.now()
    audit.save(update_fields=['state', 'started_at'])
    try:
        groups = TOOLS[audit.tool]
        findings = []
        with httpx.Client(trust_env=False, timeout=45, follow_redirects=False) as client:
            for index, category in enumerate(groups):
                response = client.post(settings.SCANNER_URL,
                    headers={'Authorization': 'Bearer ' + settings.SCANNER_TOKEN},
                    json={'domain': audit.domain, 'selector': audit.selector, 'category': category})
                response.raise_for_status()
                items = response.json()
                if not isinstance(items, list) or len(items) > 100:
                    raise ValueError('Invalid scanner response')
                findings.extend(items)
                audit.findings, audit.progress = findings, round(100 * (index + 1) / len(groups))
                audit.save(update_fields=['findings', 'progress'])
                if on_progress is not None:
                    on_progress()
        audit.score, audit.state = score(findings), 'completed'
        for finding in findings:
            if finding['status'] in {'Recomendación', 'Advertencia', 'Error'}:
                record('finding.' + finding['id'])
    except Exception:
        audit.state = 'failed'
        audit.error = 'No se pudo completar el análisis. Inténtalo más tarde.'
        record('backend.scan_error')
    audit.finished_at = timezone.now()
    audit.save()
    seconds = (audit.finished_at - audit.started_at).total_seconds()
    record(audit.state + '.' + audit.tool, seconds)


class Command(BaseCommand):
    help = 'Worker único con bloqueo advisory PostgreSQL; no programa auditorías recurrentes.'

    def handle(self, *args, **options):
        if connection.vendor != 'postgresql':
            raise CommandError('El worker requiere PostgreSQL; SQLite solo se utiliza en pruebas unitarias.')
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_try_advisory_lock(74023519)')
            if not cursor.fetchone()[0]:
                raise CommandError('Ya hay un worker activo. Concurrencia global máxima: 1.')
        self.stdout.write('Worker listo. Concurrencia global: 1.')
        # A new lock owner means any previous running process died. Do not replay network work blindly.
        for stale in Audit.objects.filter(state='running'):
            stale.state, stale.error, stale.finished_at = 'failed', 'Análisis interrumpido; vuelve a intentarlo.', timezone.now()
            stale.save()
            record('failed.' + stale.tool)
        try:
            while True:
                # Periodic cleanup is intentionally not configured; queue expiry is handled on consumption.
                expired = Audit.objects.filter(state='queued', created_at__lt=timezone.now() - timedelta(minutes=30))
                for audit in expired:
                    audit.state, audit.error, audit.finished_at = 'failed', 'La espera en cola ha caducado.', timezone.now()
                    audit.save()
                    record('failed.' + audit.tool)
                audit = Audit.objects.filter(state='queued').order_by('created_at').first()
                if audit:
                    beat('scanning')
                    execute(audit, on_progress=lambda: beat('scanning'))
                else:
                    beat('idle')
                    time.sleep(1)
        finally:
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_advisory_unlock(74023519)')
