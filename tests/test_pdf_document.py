from types import SimpleNamespace
from datetime import datetime, timezone

import pytest
from reports import views
from reports.document import ReportDocument
from reports.offers import LANGUAGES, catalogue


@pytest.mark.parametrize('requested,expected', [
    ('es', 'es'), ('ca', 'ca'), ('oc-ES-aranes', 'oc'), ('pt_PT', 'pt'),
    ('FR-fr', 'fr'), ('de', 'en'), ('ar', 'en'), ('ja', 'en'),
    ('../../secret', 'en'), ('', 'en'),
])
def test_pdf_language_selection(requested, expected):
    assert views.pdf_language(requested) == expected


@pytest.mark.django_db
@pytest.mark.parametrize('requested', [*LANGUAGES, 'de', 'zh', 'ar', 'ja', 'ko', 'pl', 'it', 'nl'])
def test_toc_and_cover_are_resolved(client, monkeypatch, requested):
    captured = []

    class CaptureDocument(ReportDocument):
        def multiBuild(self, story, **kwargs):
            passes = super().multiBuild(story, **kwargs)
            toc = self._indexingFlowables[0]
            captured.append((passes, toc._entries, toc._lastEntries, self.page))
            return passes

    monkeypatch.setattr(views, 'ReportDocument', CaptureDocument)
    finding = dict(id='spf', name='Política SPF', category='email', status='Advertencia',
                   severity='media', evidence='v=spf1 -all', explanation='No se publica una política SPF.',
                   consequences='No se dispone de evidencia suficiente.',
                   recommendation='Verifica tus emisores antes de endurecer all; prueba envíos reales.', docs=[])
    audit = SimpleNamespace(domain='example.org', state='completed', findings=[finding],
                            created_at=datetime.now(timezone.utc), score={'value': None, 'coverage': 0})
    monkeypatch.setattr(views, 'available_audit', lambda _: audit)
    response = client.get('/api/audits/00000000-0000-0000-0000-000000000001/pdf/', {'lang': requested})
    expected = views.pdf_language(requested)
    assert response.status_code == 200 and response['Content-Language'] == expected
    assert response.content.startswith(b'%PDF-')
    passes, entries, previous, pages = captured[0]
    assert passes >= 2 and entries == previous
    assert pages >= 4  # Cover, contents, findings, prices.
    assert entries[0][2] == 3
    assert any(entry[1] == catalogue(expected)['title'] for entry in entries)
    assert all(3 <= entry[2] <= pages for entry in entries)
    assert len({entry[3] for entry in entries}) == len(entries)
