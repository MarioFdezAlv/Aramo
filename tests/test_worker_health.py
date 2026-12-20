import json
import os

import pytest

from audits import worker_health as health


def test_progress_is_private_atomic_and_expires(tmp_path, monkeypatch):
    path = tmp_path / 'heartbeat'
    monkeypatch.setattr(health.time, 'monotonic', lambda: 100.0)
    health.beat('scanning', path)
    assert health.healthy(path)
    assert set(json.loads(path.read_text())) == {'pid', 'monotonic', 'phase'}
    assert path.stat().st_mode & 0o777 == 0o600
    assert list(tmp_path.iterdir()) == [path]
    monkeypatch.setattr(health.time, 'monotonic', lambda: 190.0)
    assert not health.healthy(path)
    health.beat('idle', path)
    assert health.healthy(path)


@pytest.mark.parametrize('content', [
    '', '{', '[]', '{}', 'x' * 2048,
    '{"pid":true,"monotonic":100,"phase":"idle"}',
    '{"pid":1,"monotonic":NaN,"phase":"idle"}',
    '{"pid":1,"monotonic":Infinity,"phase":"idle"}',
    '{"pid":1,"monotonic":100,"phase":"unknown"}',
])
def test_bad_or_missing_signal_fails_closed(tmp_path, content):
    path = tmp_path / 'heartbeat'
    assert not health.healthy(path)
    path.write_text(content)
    assert not health.healthy(path)


def test_dead_process_and_future_clock_are_unhealthy(tmp_path, monkeypatch):
    path = tmp_path / 'heartbeat'
    monkeypatch.setattr(health.time, 'monotonic', lambda: 100.0)
    health.beat('idle', path)
    monkeypatch.setattr(health.time, 'monotonic', lambda: 99.0)
    assert not health.healthy(path)
    monkeypatch.setattr(health.time, 'monotonic', lambda: 101.0)

    def dead(pid, signal):
        assert pid == os.getpid() and signal == 0
        raise ProcessLookupError

    monkeypatch.setattr(health.os, 'kill', dead)
    assert not health.healthy(path)


def test_invalid_phase_does_not_replace_signal(tmp_path):
    path = tmp_path / 'heartbeat'
    with pytest.raises(ValueError):
        health.beat('domain.example', path)
    assert not path.exists()
