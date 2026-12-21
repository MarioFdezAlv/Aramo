from concurrent.futures import ThreadPoolExecutor

import pytest
from django.utils import timezone

from audits.models import Audit
from reports.cache import PDFCache
from reports import cache, views


def test_cache_bounds_expiry_and_failure(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(cache, 'monotonic', lambda: now[0])
    store = PDFCache(max_bytes=6, max_entries=2, ttl=10)
    assert store.get_or_build('a', lambda: b'aaa') == b'aaa'
    store.get_or_build('b', lambda: b'bbb')
    store.get_or_build('a', lambda: pytest.fail('must reuse'))
    store.get_or_build('c', lambda: b'ccc')
    assert set(store.entries) == {'a', 'c'} and store.size == 6
    store.get_or_build('large', lambda: b'x' * 7)
    assert 'large' not in store.entries and store.size == 6
    now[0] = 11
    assert store.get_or_build('a', lambda: b'new') == b'new'
    assert store.size == 3
    with pytest.raises(ValueError):
        store.get_or_build('bad', lambda: (_ for _ in ()).throw(ValueError()))
    assert 'bad' not in store.entries


def test_cache_single_flight():
    store = PDFCache()
    calls = []
    def build():
        calls.append(1)
        return b'pdf'
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(lambda _: store.get_or_build('same', build), range(32))) == [b'pdf'] * 32
    assert len(calls) == 1


@pytest.mark.django_db
def test_pdf_cache_keeps_language_data_and_availability_checks(client, monkeypatch):
    monkeypatch.setattr(views, 'pdf_cache', PDFCache())
    calls = []
    def render(audit, language):
        calls.append(language)
        return b'%PDF-fixture'
    monkeypatch.setattr(views, 'render_pdf', render)
    audit = Audit.objects.create(domain='example.com', state='completed')
    url = f'/api/audits/{audit.pk}/pdf/'
    for _ in range(2):
        response = client.get(url)
        assert response.status_code == 200 and response['Cache-Control'] == 'no-store'
    assert calls == ['es']
    client.get(url, {'lang': 'en'})
    assert calls == ['es', 'en']
    audit.score = {'value': 50}
    audit.save()
    client.get(url)
    assert len(calls) == 3
    audit.state = 'failed'
    audit.save()
    assert client.get(url).status_code == 409
    audit.state = 'completed'
    audit.save()
    from datetime import timedelta
    Audit.objects.filter(pk=audit.pk).update(created_at=timezone.now() - timedelta(days=8))
    assert client.get(url).status_code == 404
    assert len(calls) == 3
