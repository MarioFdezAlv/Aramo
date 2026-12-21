from datetime import timedelta

import pytest
from django.utils import timezone

from audits.models import Audit, QueueSlot
from audits.queue import ClaimLost, claim_next, finish, renew_lease, save_progress
from audits.management.commands.runworker import recover_expired

pytestmark = pytest.mark.django_db


def test_claim_is_not_repeated_and_finishing_releases_slot():
    audit = Audit.objects.create(domain='example.com')
    slot = QueueSlot.objects.first()
    slot.audit = audit
    slot.save()
    claimed = claim_next()
    assert claimed.pk == audit.pk and claimed.claim_token is not None
    assert claim_next() is None
    save_progress(claimed, claimed.claim_token, [], 100)
    finish(claimed, claimed.claim_token, 'completed', score={})
    slot.refresh_from_db()
    assert slot.audit_id is None
    audit.refresh_from_db()
    assert audit.state == 'completed' and audit.claim_token is None


def test_expired_owner_cannot_renew_or_finish_even_before_recovery():
    Audit.objects.create(domain='example.com')
    claimed = claim_next()
    Audit.objects.filter(pk=claimed.pk).update(lease_expires_at=timezone.now() - timedelta(seconds=1))
    with pytest.raises(ClaimLost):
        renew_lease(claimed, claimed.claim_token)
    with pytest.raises(ClaimLost):
        save_progress(claimed, claimed.claim_token, [], 50)
    with pytest.raises(ClaimLost):
        finish(claimed, claimed.claim_token, 'completed', score={})
    recover_expired()
    claimed.refresh_from_db()
    assert claimed.state == 'failed'


def test_recovery_does_not_touch_live_claim():
    Audit.objects.create(domain='example.com')
    claimed = claim_next()
    token = claimed.claim_token
    recover_expired()
    claimed.refresh_from_db()
    assert claimed.state == 'running' and claimed.claim_token == token
