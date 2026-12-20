from datetime import timedelta
from unittest.mock import Mock

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from audits.models import Audit, RateBucket
from audits.management.commands.runworker import execute
from leads.models import Lead
from monitoring.models import DailyMetric

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient(enforce_csrf_checks=True)


def post(client, path, data):
    token = client.get('/api/csrf/').json()['csrfToken']
    return client.post(path, data, format='json', HTTP_X_CSRFTOKEN=token)


def test_anonymous_write_requires_csrf(client):
    assert client.post('/api/audits/', {'domain': 'example.com'}, format='json').status_code == 403
    assert post(client, '/api/audits/', {'domain': 'example.com'}).status_code == 202


@pytest.mark.parametrize('domain', ['http://127.0.0.1', '127.0.0.1', 'example.com;touch /tmp/x', 'metadata.internal'])
def test_invalid_target_rejected_before_queue(client, domain):
    assert post(client, '/api/audits/', {'domain': domain}).status_code == 400
    assert Audit.objects.count() == 0


def test_rate_limit_ignores_spoofed_forwarded_ip(client):
    for _ in range(5):
        assert post(client, '/api/audits/', {'domain': 'example.com'}).status_code == 202
    assert post(client, '/api/audits/', {'domain': 'example.com'}).status_code == 429
    assert all('127.0.0.1' not in key for key in RateBucket.objects.values_list('key', flat=True))


def test_bounded_queue(client):
    Audit.objects.bulk_create([Audit(domain='example.com') for _ in range(20)])
    assert post(client, '/api/audits/', {'domain': 'example.org'}).status_code == 503


def test_cache_creates_new_report_token_without_new_work(client):
    old = Audit.objects.create(domain='example.com', state='completed', finished_at=timezone.now(),
        findings=[], score={'value': None, 'coverage': 0})
    result = post(client, '/api/audits/', {'domain': 'example.com'}).json()
    assert result['cached']
    assert result['id'] != str(old.id)
    assert result['state'] == 'completed'


def test_report_expiry_and_non_indexable(client):
    audit = Audit.objects.create(domain='example.com')
    response = client.get(f'/api/audits/{audit.id}/')
    assert response['X-Robots-Tag'] == 'noindex, nofollow, noarchive'
    assert response['Cache-Control'] == 'no-store'
    Audit.objects.filter(pk=audit.id).update(created_at=timezone.now() - timedelta(days=8))
    assert client.get(f'/api/audits/{audit.id}/').status_code == 404
    assert client.get('/api/audits/').status_code == 405


def test_lead_consent_and_deletion(client):
    assert post(client, '/api/leads/', {'email': 'test@example.com', 'service': 'correo', 'consent': False}).status_code == 400
    response = post(client, '/api/leads/', {'email': 'test@example.com', 'service': 'correo', 'consent': True})
    assert response.status_code == 201
    token = response.json()['delete_token']
    assert Lead.objects.get().delete_hash != token
    assert post(client, '/api/leads/delete/', {'token': 'x' * 30}).status_code == 404
    assert post(client, '/api/leads/delete/', {'token': token}).status_code == 204
    assert not Lead.objects.exists()


def test_worker_to_pdf_flow_with_simulated_scanner(client, monkeypatch):
    from scanners.core import Finding, Status
    finding = Finding('dns.a', 'Registro A', 'dns', Status.OK, 'informativa', '<script>alert(1)</script>',
        'Dirección pública.', 'Disponible.', 'Mantén actualizado el registro.', ['https://www.rfc-editor.org/rfc/rfc1035'])
    response = Mock()
    response.json.return_value = [finding.json()]
    monkeypatch.setattr('httpx.Client.post', lambda *a, **kw: response)
    result = post(client, '/api/audits/', {'domain': 'example.com', 'tool': 'dns'}).json()
    audit = Audit.objects.get(id=result['id'])
    assert client.get(f'/api/audits/{audit.id}/pdf/').status_code == 409
    progressed = []
    execute(audit, on_progress=lambda: progressed.append(Audit.objects.get(pk=audit.pk).progress))
    assert progressed == [100]
    detail = client.get(f'/api/audits/{audit.id}/').json()
    assert detail['state'] == 'completed'
    assert detail['progress'] == 100
    assert detail['score']['value'] == 100
    report = client.get(f'/api/audits/{audit.id}/pdf/')
    assert report.status_code == 200
    assert report.content.startswith(b'%PDF-')
    assert DailyMetric.objects.filter(key='completed.dns', count=1).exists()


def test_worker_failure_is_recorded(client, monkeypatch):
    import httpx
    def fail(*args, **kwargs):
        raise httpx.ConnectError('private internal connection detail')
    monkeypatch.setattr('httpx.Client.post', fail)
    audit = Audit.objects.create(domain='example.com')
    progressed = Mock()
    execute(audit, on_progress=progressed)
    progressed.assert_not_called()
    audit.refresh_from_db()
    assert audit.state == 'failed'
    assert 'private' not in audit.error
    assert DailyMetric.objects.filter(key='backend.scan_error').exists()


def test_admin_requires_authentication(client):
    response = client.get('/admin/monitoring/dailymetric/')
    assert response.status_code == 302
    assert '/admin/login/' in response['Location']
