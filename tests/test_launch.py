import json
from datetime import timedelta
from io import StringIO

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from audits.models import Audit, RateBucket
from config.public_site import load_site, production_security
from leads.models import Lead


@pytest.fixture
def site():
    return {'origin': 'https://aramo.example.org', 'owner': 'Owner', 'email': 'contact@example.org',
            'repository': 'https://github.com/example/aramo',
            'offers': [{'title': 'SPF <seguro>', 'price': '100 EUR, impuestos incluidos', 'scope': 'Un dominio.'}],
            'pages': {key: ['Contenido revisado.'] for key in
                      ('sobre-nosotros', 'privacidad', 'aviso-legal', 'codigo-abierto')}}


def test_site_rejects_missing_extra_and_unsafe_configuration(tmp_path, site):
    path = tmp_path / 'site.json'
    path.write_text(json.dumps(site))
    assert load_site(path)['offers'] == site['offers']
    assert load_site(None) is None
    with pytest.raises(ImproperlyConfigured):
        load_site(None, required=True)
    for key, value in [('email', 'not-email'), ('origin', 'http://example.org'),
                       ('repository', 'javascript:alert(1)'), ('offers', 'invalid'), ('pages', {}),
                       ('secret', 'must-not-be-exposed')]:
        path.write_text(json.dumps({**site, key: value}))
        with pytest.raises(ImproperlyConfigured):
            load_site(path)


def test_production_fail_closed(site):
    env = {'ARAMO_ENV': 'production', 'HTTPS': '1', 'TRUST_PROXY': '1',
           'ALLOWED_HOSTS': 'aramo.example.org', 'DJANGO_SECRET_KEY': 'aB9qF0!nM8rL3sX7vC2wD6zK5pG1hJ4tY' * 2}
    secure = production_security(env, site)
    assert secure['SESSION_COOKIE_SECURE'] and secure['SECURE_SSL_REDIRECT']
    assert secure['SECURE_PROXY_SSL_HEADER'] == ('HTTP_X_FORWARDED_PROTO', 'https')
    assert production_security({}, None) == {}
    for key, value in [('HTTPS', '0'), ('TRUST_PROXY', '0'), ('ALLOWED_HOSTS', '*'),
                       ('DJANGO_SECRET_KEY', 'test-key'), ('TEST_POSTGRES', '1'),
                       ('DJANGO_SETTINGS_MODULE', 'config.test_settings'), ('ARAMO_ENV', 'prod')]:
        with pytest.raises(ImproperlyConfigured):
            production_security({**env, key: value}, site)
    with pytest.raises(ImproperlyConfigured):
        production_security(env, None)


@pytest.mark.django_db
def test_public_content_pdf_and_disabled_lead_collection(settings, site, monkeypatch):
    settings.PUBLIC_SITE = site
    client = Client()
    response = client.get('/api/site/')
    assert response.json() == {'site': {**site, 'offers': []}}
    assert response['Cache-Control'] == 'no-store'
    assert client.post('/api/leads/', '{}', content_type='application/json').status_code == 400
    assert not Lead.objects.exists()
    audit = Audit.objects.create(domain='example.org', state='completed', score={'value': 100, 'coverage': 100})
    from reports import views
    original = views.Paragraph
    paragraphs = []

    def capture(text, style):
        paragraphs.append(text)
        return original(text, style)

    monkeypatch.setattr(views, 'Paragraph', capture)
    report = client.get(f'/api/audits/{audit.id}/pdf/')
    assert report.status_code == 200 and report.content.startswith(b'%PDF-')
    assert not any('100 EUR' in p for p in paragraphs)
    assert not any('SPF &lt;seguro&gt;' in p for p in paragraphs)
    assert not any('contact@example.org' in p for p in paragraphs)


@pytest.mark.django_db(transaction=True)
def test_retention_removes_only_expired_records(tmp_path, monkeypatch):
    # transaction=True: runretention calls close_old_connections(), which closes the
    # connection (CONN_MAX_AGE=0). Inside the default django_db atomic wrapper that
    # breaks the test's own transaction ("the connection is closed"). In production
    # the command runs in a dedicated container outside any request transaction, so
    # Django simply reconnects; this marker reproduces that real behaviour.
    now = timezone.now()
    old = Audit.objects.create(domain='old.example.org')
    fresh = Audit.objects.create(domain='fresh.example.org')
    Audit.objects.filter(pk=old.pk).update(created_at=now - timedelta(days=8))
    lead = Lead.objects.create(email='old@example.org', service='dns', delete_hash='a' * 64)
    Lead.objects.filter(pk=lead.pk).update(created_at=now - timedelta(days=91))
    RateBucket.objects.create(key='expired', count=1, expires_at=now - timedelta(seconds=1))
    from audits.management.commands import runretention
    monkeypatch.setattr(runretention, 'Path', lambda _: tmp_path / 'heartbeat')
    call_command('runretention', once=True, stdout=StringIO())
    assert list(Audit.objects.values_list('id', flat=True)) == [fresh.pk]
    assert not Lead.objects.exists() and not RateBucket.objects.exists()
    assert (tmp_path / 'heartbeat').exists()
