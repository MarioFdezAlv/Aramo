"""Opt-in end-to-end check against a running native scanner RPC (never CI default)."""
import os

import pytest

from audits.models import Audit
from audits.management.commands.runworker import execute

LIVE_URL = os.environ.get('ARAMO_LIVE_SCANNER_URL')
LIVE_TOKEN = os.environ.get('ARAMO_LIVE_SCANNER_TOKEN')
pytestmark = pytest.mark.skipif(
    not LIVE_URL or not LIVE_TOKEN,
    reason='Set ARAMO_LIVE_SCANNER_URL and ARAMO_LIVE_SCANNER_TOKEN to run',
)


@pytest.mark.django_db
def test_worker_completes_and_renders_pdf_with_native_rpc(client, settings):
    settings.SCANNER_URL = LIVE_URL
    settings.SCANNER_TOKEN = LIVE_TOKEN
    audit = Audit.objects.create(domain='example.com', tool='dns', state='queued')
    execute(audit)
    audit.refresh_from_db()
    assert audit.state == 'completed'
    assert audit.progress == 100
    assert audit.findings and audit.score['value'] is not None
    response = client.get(f'/api/audits/{audit.id}/pdf/')
    assert response.status_code == 200
    assert response.content.startswith(b'%PDF-')
