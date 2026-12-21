"""Queue admission and lease primitives shared by API and workers."""
import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import Audit, Gate, QueueSlot

QUEUE_CAPACITY = 20
LEASE_SECONDS = 120
ACTIVE_STATES = ('queued', 'running')


class QueueFull(Exception):
    pass


class ClaimLost(Exception):
    pass


def claim_slot():
    # Avoid a join: PostgreSQL cannot lock the nullable side of an outer join.
    return (QueueSlot.objects.select_for_update(skip_locked=True)
            .filter(audit_id__isnull=True).order_by('slot').first())


def assign_slot(slot, audit):
    claimed = QueueSlot.objects.filter(pk=slot.pk, audit_id__isnull=True).update(audit=audit)
    if claimed != 1:
        raise QueueFull
    slot.audit = audit


def claim_admission_slot():
    """Claim capacity without serializing the normal path on the singleton Gate."""
    legacy = Audit.objects.filter(state__in=ACTIVE_STATES, queue_slot__isnull=True).exists()
    if legacy:
        Gate.objects.select_for_update().get(pk=1)
        if Audit.objects.filter(state__in=ACTIVE_STATES).count() >= QUEUE_CAPACITY:
            raise QueueFull
    slot = claim_slot()
    if slot is None:
        raise QueueFull
    # If a legacy row appeared after the first check, roll back rather than
    # admitting concurrently with the Gate-protected fallback.
    if not legacy and Audit.objects.filter(state__in=ACTIVE_STATES, queue_slot__isnull=True).exists():
        raise QueueFull
    return slot


def release_slot(audit):
    QueueSlot.objects.filter(audit_id=audit.pk).update(audit=None)


def claim_values():
    now = timezone.now()
    return {
        'state': 'running', 'started_at': now, 'claim_token': uuid.uuid4(),
        'lease_expires_at': now + timedelta(seconds=LEASE_SECONDS),
        'findings': [], 'progress': 0, 'error': '',
    }


def claim_queryset(queryset):
    """Claim one row, then commit before any network work starts."""
    with transaction.atomic():
        audit = queryset.first()
        if audit is None:
            return None
        values = claim_values()
        claimed = Audit.objects.filter(pk=audit.pk, state='queued').update(**values)
        if claimed != 1:
            return None
        audit.refresh_from_db()
        return audit


def claim_next():
    return claim_queryset(Audit.objects.select_for_update(skip_locked=True)
                          .filter(state='queued').order_by('created_at'))


def claim_specific(pk):
    return claim_queryset(Audit.objects.select_for_update().filter(pk=pk, state='queued'))


def conditional_running(audit, token):
    if token is None:
        raise ClaimLost
    return Audit.objects.filter(pk=audit.pk, state='running', claim_token=token,
                                lease_expires_at__gt=timezone.now())


def renew_lease(audit, token):
    lease = timezone.now() + timedelta(seconds=LEASE_SECONDS)
    if conditional_running(audit, token).update(lease_expires_at=lease) != 1:
        raise ClaimLost
    audit.lease_expires_at = lease


def save_progress(audit, token, findings, progress):
    lease = timezone.now() + timedelta(seconds=LEASE_SECONDS)
    with transaction.atomic():
        updated = conditional_running(audit, token).update(
            findings=findings, progress=progress, lease_expires_at=lease)
        if updated != 1:
            raise ClaimLost
    audit.findings, audit.progress, audit.lease_expires_at = findings, progress, lease


def finish(audit, token, state, score=None, error=''):
    """Terminal transition, slot release and metrics commit or roll back together."""
    from monitoring.service import record

    now = timezone.now()
    seconds = (now - audit.started_at).total_seconds()
    with transaction.atomic():
        values = {
            'state': state, 'finished_at': now, 'claim_token': None,
            'lease_expires_at': None, 'findings': audit.findings, 'progress': audit.progress,
            'error': error,
        }
        if state == 'completed':
            values['score'] = score
        updated = conditional_running(audit, token).update(**values)
        if updated != 1:
            raise ClaimLost
        release_slot(audit)
        if state == 'completed':
            for finding in audit.findings:
                if finding.get('status') in {'Recomendación', 'Advertencia', 'Error'}:
                    record('finding.' + finding['id'])
        else:
            record('backend.scan_error')
        record(f'{state}.{audit.tool}', seconds)
    audit.refresh_from_db()
