import json
from pathlib import Path

import pytest
from reports.localization import messages, translate, localize_finding
from reports.offers import LANGUAGES

LANGS = [lang for lang in LANGUAGES if lang != 'es']


@pytest.mark.parametrize('lang', LANGS)
def test_source_coverage(lang):
    root = Path(__file__).parents[1] / 'backend/reports/translations'
    source = json.loads((root / 'source.json').read_text())
    assert all(key in messages(lang) and messages(lang)[key] for key in source)


@pytest.mark.parametrize('lang', LANGS)
def test_dynamic_templates_and_raw_values(lang):
    table = messages(lang)
    assert translate('Registros AAAA', lang) == table['Registros '] + 'AAAA'
    assert translate('TLS 1.3 negociado con validación del certificado.', lang) == 'TLS 1.3' + table[' negociado con validación del certificado.']
    for value in ['v=spf1 include:_spf.example.org -all', 'v=DKIM1; p=SGVsbG8=', 'https://example.org/a?x=1', '<script>alert(1)</script>', '192.0.2.1', 'server: Example']:
        assert translate(value, lang) == value
    assert 'https://example.org/a?x=1' in translate('HTTP 200; destino: https://example.org/a?x=1', lang)
    assert translate('Sin registro SPF.', lang) != 'Sin registro SPF.'
    composite = 'Política all permisiva o neutral.; Softfail (~all): política transitoria, no rechazo estricto.'
    assert translate(composite, lang) == table['Política all permisiva o neutral.'] + '; ' + table['Softfail (~all): política transitoria, no rechazo estricto.']


@pytest.mark.django_db
@pytest.mark.parametrize('lang', LANGS)
def test_api_localizes_without_mutating_audit(client, lang):
    from audits.models import Audit
    finding = dict(id='spf', name='Política SPF', category='email', status='Advertencia', severity='alta',
                   evidence='Sin registro SPF.', explanation='No se publica una política SPF.',
                   consequences='Una configuración incorrecta puede facilitar suplantaciones o afectar a la entrega del correo.',
                   recommendation='Publica un único SPF que incluya solo a tus emisores autorizados.', docs=[], weight=1)
    audit = Audit.objects.create(domain='example.org', state='completed', findings=[finding])
    response = client.get(f'/api/audits/{audit.id}/?lang={lang}')
    assert response.status_code == 200
    result = response.json()
    assert result['language'] == lang
    assert result['findings'][0]['explanation'] == translate(finding['explanation'], lang)
    assert result['findings'][0]['status'] == 'Advertencia'
    assert localize_finding(finding, lang, labels=True)['status'] == messages(lang)['Advertencia']
    audit.refresh_from_db()
    assert audit.findings == [finding]


def test_scanner_new_text_requires_catalogue_update():
    import ast
    root = Path(__file__).parents[1]
    current = set()
    for path in (root / 'backend/scanners').rglob('*.py'):
        for node in ast.walk(ast.parse(path.read_text())):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and ' ' in node.value and len(node.value) > 10
                    and not node.value.startswith(('http', 'SELECT', '%'))):
                current.add(node.value)
    source = json.loads((root / 'backend/reports/translations/source.json').read_text())
    assert current == set(source)


@pytest.mark.parametrize('lang', LANGS)
def test_all_dynamic_source_shapes(lang):
    samples = [
        'Consulta pública de registros TXT. Su ausencia puede ser intencionada.',
        'No se pudo negociar TLS 1.2; no demuestra por sí solo que esté deshabilitado.',
        'Emisor: CN=Example CA; negociado: TLSv1.3.',
        'Caduca: 2027-01-01T00:00:00+00:00; días restantes: 30.',
        '3 términos con consultas en el recorrido estático. Macros SPF: necesitan contexto de un mensaje real.',
        'Cabecera no observada.; CSP frame-ancestors: self',
    ]
    for index, text in enumerate(samples):
        if lang == 'gl' and index in (2, 3):
            assert translate(text, lang) == text  # Identical legitimate Galician wording.
        else:
            assert translate(text, lang) != text
    assert 'CN=Example CA' in translate(samples[2], lang)
    assert '2027-01-01T00:00:00+00:00' in translate(samples[3], lang)
    assert translate(samples[-1], lang).endswith('; CSP frame-ancestors: self')
