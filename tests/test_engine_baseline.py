"""Lock the real Python scanner semantics before considering Engine migration."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('python_findings', ROOT / 'engine/benchmarks/python_findings.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_production_http_findings_match_frozen_baseline(monkeypatch):
    import socket

    def forbidden(*args, **kwargs):
        raise AssertionError('Offline corpus must not access the network')

    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'getaddrinfo', forbidden)
    expected = json.loads((ROOT / 'engine/fixtures/python-http-findings-v1.json').read_text())
    assert module.baseline() == expected


def test_unknown_is_not_success():
    result = module.baseline()['cases']['network_unknown']
    assert result['score']['value'] is None
    assert result['score']['coverage'] == 0
    assert len(result['findings']) == 2
