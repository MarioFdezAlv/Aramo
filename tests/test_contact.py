import pytest
from django.core import mail
from django.test import override_settings
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db
PAYLOAD = {'email': 'visitor@example.org', 'message': 'Necesito ayuda con mi dominio.', 'consent': True}


def test_contact_disabled():
    with override_settings(CONTACT_ENABLED=False):
        assert APIClient().post('/api/contact/', PAYLOAD, format='json').status_code == 503


@override_settings(CONTACT_ENABLED=True, CONTACT_TO_EMAIL='owner@example.org',
                   DEFAULT_FROM_EMAIL='sender@example.org',
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
def test_contact_fixed_recipient_and_no_lead():
    from leads.models import Lead
    client = APIClient()
    assert client.post('/api/contact/', PAYLOAD, format='json').status_code == 202
    assert mail.outbox[0].to == ['owner@example.org']
    assert mail.outbox[0].from_email == 'sender@example.org'
    assert mail.outbox[0].reply_to == [PAYLOAD['email']]
    assert not Lead.objects.exists()
    assert client.post('/api/contact/', {**PAYLOAD, 'consent': False}, format='json').status_code == 400


def test_contact_csrf():
    assert APIClient(enforce_csrf_checks=True).post('/api/contact/', PAYLOAD, format='json').status_code == 403


@override_settings(CONTACT_ENABLED=True)
def test_contact_failure(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError('secret SMTP diagnostic')
    monkeypatch.setattr('leads.contact.EmailMessage.send', fail)
    response = APIClient().post('/api/contact/', PAYLOAD, format='json')
    assert response.status_code == 503
    assert 'secret' not in str(response.data)


def test_contact_throttle():
    with override_settings(CONTACT_ENABLED=False):
        client = APIClient()
        for _ in range(3):
            assert client.post('/api/contact/', PAYLOAD, format='json').status_code == 503
        assert client.post('/api/contact/', PAYLOAD, format='json').status_code == 429
