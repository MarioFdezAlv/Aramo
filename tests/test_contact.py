import pytest
from django.test import override_settings
from rest_framework.test import APIClient
from leads.models import Lead

pytestmark = pytest.mark.django_db
PAYLOAD = {'email': 'visitor@example.org', 'service': 'correo',
           'description': 'Necesito ayuda con mi dominio.', 'willing_to_pay': True, 'consent': True}


@override_settings(PUBLIC_SITE={'owner': 'Example'}, EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
def test_interest_stored_without_mail():
    from django.core import mail
    client = APIClient()
    response = client.post('/api/leads/', PAYLOAD, format='json')
    assert response.status_code == 201
    lead = Lead.objects.get()
    assert lead.description == PAYLOAD['description'] and lead.willing_to_pay
    assert not getattr(mail, 'outbox', [])
    assert client.post('/api/leads/delete/', {'token': response.data['delete_token']}, format='json').status_code == 204
    assert not Lead.objects.exists()


def test_interest_validation_and_throttle():
    client = APIClient()
    assert client.post('/api/leads/', {**PAYLOAD, 'consent': False}, format='json').status_code == 400
    assert client.post('/api/leads/', {**PAYLOAD, 'description': 'x' * 2001}, format='json').status_code == 400
    for _ in range(3):
        assert client.post('/api/leads/', PAYLOAD, format='json').status_code == 201
    assert client.post('/api/leads/', PAYLOAD, format='json').status_code == 429


def test_interest_csrf():
    assert APIClient(enforce_csrf_checks=True).post('/api/leads/', PAYLOAD, format='json').status_code == 403


def test_old_mail_endpoint_disabled():
    assert APIClient().post('/api/contact/', PAYLOAD, format='json').status_code == 410


def test_private_statistics(client, django_user_model):
    assert client.get('/admin/statistics/').status_code == 302
    user = django_user_model.objects.create_user(username='viewer', password='test-only-password', is_staff=True)
    client.force_login(user)
    assert client.get('/admin/statistics/').status_code == 403
    user.is_superuser = True
    user.save()
    assert client.get('/admin/statistics/').status_code == 200
    assert client.get('/admin/leads/lead/').status_code == 200


def test_aggregate_page_load(client):
    from monitoring.models import DailyMetric
    client.get('/api/site/')
    assert DailyMetric.objects.get(key='page.load').count == 1


def test_admin_login_origin_policy(client):
    response = client.get('/admin/login/')
    assert response.status_code == 200
    assert response['Referrer-Policy'] == 'same-origin'
    assert client.get('/api/site/')['Referrer-Policy'] == 'no-referrer'
