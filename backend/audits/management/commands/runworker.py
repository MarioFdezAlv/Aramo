from datetime import timedelta
import time

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, transaction
from django.db.models import Q
from django.utils import timezone

from audits.models import Audit
from audits.queue import (ClaimLost, claim_next, claim_specific, finish, renew_lease,
                          save_progress)
from audits.worker_health import beat
from monitoring.service import record
from scanners.core import score
from scanners.engine import TOOLS

QUEUE_EXPIRY = timedelta(minutes=30)
MAINTENANCE_SECONDS = 5


def execute(audit, on_progress=None, claim_token=None):
    # Direct callers retain the old helper API; workers pass an existing claim.
    if claim_token is None:
        claimed = claim_specific(audit.pk)
        if claimed is None:
            return
        audit, claim_token = claimed, claimed.claim_token
    try:
        renew_lease(audit, claim_token)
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
                progress = round(100 * (index + 1) / len(groups))
                save_progress(audit, claim_token, findings, progress)
                if on_progress is not None:
                    on_progress()
        final_score = score(findings)
        audit.findings, audit.score = findings, final_score
        finish(audit, claim_token, 'completed', score=final_score)
    except ClaimLost:
        # Recovery won the lease; never overwrite its terminal state or metrics.
        return
    except Exception:
        try:
            audit.error = 'No se pudo completar el análisis. Inténtalo más tarde.'
            finish(audit, claim_token, 'failed', error=audit.error)
        except Exception:
            # A database failure leaves the lease for recovery; never strand a
            # terminal update behind a failing metrics write.
            return


def recover_expired():
    """Fail only expired leases; conditional updates fence stale owners."""
    now = timezone.now()
    cutoff = now - timedelta(seconds=120)
    candidates = Audit.objects.filter(state='running').filter(
        Q(lease_expires_at__lt=now) |
        Q(lease_expires_at__isnull=True, started_at__lt=cutoff)).order_by('lease_expires_at')[:100]
    for audit in candidates:
        with transaction.atomic():
            eligible = Q(lease_expires_at__lt=now) | Q(
                lease_expires_at__isnull=True, started_at__lt=cutoff)
            updated = Audit.objects.filter(pk=audit.pk, state='running').filter(eligible).update(
                state='failed', error='Análisis interrumpido; vuelve a intentarlo.',
                finished_at=now, claim_token=None, lease_expires_at=None)
            if updated == 1:
                from audits.queue import release_slot
                release_slot(audit)
                record('failed.' + audit.tool)


def expire_queued():
    cutoff = timezone.now() - QUEUE_EXPIRY
    candidates = Audit.objects.filter(state='queued', created_at__lt=cutoff).order_by('created_at')[:100]
    for audit in candidates:
        with transaction.atomic():
            updated = Audit.objects.filter(
                pk=audit.pk, state='queued', created_at__lt=cutoff).update(
                state='failed', error='La espera en cola ha caducado.', finished_at=timezone.now(),
                claim_token=None, lease_expires_at=None)
            if updated == 1:
                from audits.queue import release_slot
                release_slot(audit)
                record('failed.' + audit.tool)


class Command(BaseCommand):
    help = 'Workers concurrentes con claims atómicos y leases; no programa auditorías recurrentes.'

    def handle(self, *args, **options):
        if settings.DATABASES['default']['ENGINE'] != 'django.db.backends.postgresql':
            raise CommandError('El worker requiere PostgreSQL; SQLite solo se utiliza en pruebas unitarias.')
        self.stdout.write('Worker listo. Reclamación atómica y leases de 120 segundos.')
        last_maintenance = 0.0
        try:
            while True:
                close_old_connections()
                now = time.monotonic()
                if now - last_maintenance >= MAINTENANCE_SECONDS:
                    recover_expired()
                    expire_queued()
                    last_maintenance = now
                audit = claim_next()
                if audit:
                    beat('scanning')
                    execute(audit, on_progress=lambda: beat('scanning'), claim_token=audit.claim_token)
                else:
                    beat('idle')
                    time.sleep(1)
        finally:
            # Active jobs keep their leases. Another worker recovers them after expiry;
            # no startup path fails or replays another worker's live work.
            pass
