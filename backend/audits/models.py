import uuid
from django.db import models


class Gate(models.Model):
    """Singleton, locked transactionally to bound queue admission across API processes."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)


class RateBucket(models.Model):
    key = models.CharField(max_length=96, primary_key=True)
    count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)


class Audit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    domain = models.CharField(max_length=253)
    selector = models.CharField(max_length=100, blank=True)
    tool = models.CharField(max_length=24, default='all')
    state = models.CharField(max_length=12, default='queued', db_index=True)
    progress = models.PositiveSmallIntegerField(default=0)
    findings = models.JSONField(default=list)
    score = models.JSONField(default=dict)
    error = models.CharField(max_length=160, blank=True)
    cached = models.BooleanField(default=False)
    claim_token = models.UUIDField(null=True, blank=True, editable=False)
    lease_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=['domain', 'tool', 'selector', 'created_at']),
            models.Index(fields=['state', 'created_at'], name='audit_queue_idx'),
        ]
        constraints = [models.CheckConstraint(
            condition=models.Q(state__in=['queued', 'running', 'completed', 'failed']),
            name='audit_state_valid',
        )]


class QueueSlot(models.Model):
    """Twenty atomically claimable admissions; null means available."""
    slot = models.PositiveSmallIntegerField(primary_key=True)
    audit = models.OneToOneField(Audit, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name='queue_slot')
