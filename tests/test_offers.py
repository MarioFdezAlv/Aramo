import pytest
from reports.offers import LANGUAGES, catalogue


@pytest.mark.parametrize('language', LANGUAGES)
def test_draft_offers(language, client):
    response = client.get('/api/offers/', {'lang': language})
    assert response.status_code == 200
    data = response.json()
    assert data['language'] == language
    assert data['draft'] is True
    assert [offer['price'] for offer in data['offers']] == ['59 €', '119 €', '149 €', '229 €']
    assert all(offer['scope'] for offer in data['offers'])
    assert data['notice'] and data['terms']


def test_catalogue_path_allowlist():
    assert catalogue('../../settings') == catalogue('es')


@pytest.mark.django_db
@pytest.mark.parametrize('language', LANGUAGES)
def test_pdf_with_localized_tariffs(language, client):
    from audits.models import Audit
    audit = Audit.objects.create(domain='example.org', state='completed',
                                 score={'value': 100, 'coverage': 100})
    response = client.get(f'/api/audits/{audit.id}/pdf/', {'lang': language})
    assert response.status_code == 200
    assert response.content.startswith(b'%PDF-')
    assert len(response.content) > 10000
