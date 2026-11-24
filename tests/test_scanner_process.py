import importlib
import multiprocessing
import time

import pytest
from scanners.core import ScanError


def slow_scan(pipe, domain, selector, category):
    time.sleep(10)


def test_hard_timeout_terminates_scanner_process(monkeypatch):
    monkeypatch.setenv('SCANNER_TOKEN', 'test-only-token')
    server = importlib.import_module('scanners.server')
    monkeypatch.setattr(server, 'child_scan', slow_scan)
    before = {p.pid for p in multiprocessing.active_children()}
    started = time.monotonic()
    with pytest.raises(ScanError, match='Tiempo máximo'):
        server.bounded_scan('example.com', '', 'dns', timeout=.1)
    assert time.monotonic() - started < 4
    assert {p.pid for p in multiprocessing.active_children()} == before
