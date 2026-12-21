"""Real PostgreSQL checks, skipped only in the lightweight SQLite test run."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connection, connections
from django.test import RequestFactory
from rest_framework.test import APIClient

from audits.models import Audit, Gate, QueueSlot
from audits.throttle import consume

pytestmark = pytest.mark.django_db(transaction=True)


def require_postgres():
    if connection.vendor != 'postgresql':
        pytest.skip('PostgreSQL integration test')


def test_postgres_throttle_is_atomic():
    require_postgres()
    barrier = Barrier(10)
    def attempt(_):
        connections.close_all()
        try:
            barrier.wait()
            return consume(RequestFactory().get('/', REMOTE_ADDR='192.0.2.1'), 'parallel', 5, 3600)
        finally:
            connections.close_all()
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(attempt, range(10)))
    assert sum(results) == 5


@pytest.mark.parametrize('legacy', [False, True])
def test_postgres_queue_admission_is_atomic(legacy):
    require_postgres()
    Gate.objects.get_or_create(pk=1)
    for number in range(1, 21):
        QueueSlot.objects.get_or_create(slot=number)
    audits = Audit.objects.bulk_create([Audit(domain='example.com') for _ in range(19)])
    if not legacy:
        for number, audit in enumerate(audits, 1):
            QueueSlot.objects.filter(slot=number).update(audit=audit)
    barrier = Barrier(6)
    def attempt(index):
        connections.close_all()
        try:
            client = APIClient(enforce_csrf_checks=True)
            token = client.get('/api/csrf/').json()['csrfToken']
            barrier.wait()
            return client.post('/api/audits/', {'domain': 'example.org'}, format='json',
                               HTTP_X_CSRFTOKEN=token, REMOTE_ADDR=f'192.0.2.{index + 1}').status_code
        finally:
            connections.close_all()
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(attempt, range(6)))
    assert results.count(202) == 1
    assert results.count(503) == 5
    assert Audit.objects.count() == 20


def test_postgres_claims_are_unique():
    require_postgres()
    from audits.queue import claim_next
    Audit.objects.bulk_create([Audit(domain='example.com') for _ in range(12)])
    barrier = Barrier(6)
    def attempt(_):
        connections.close_all()
        try:
            barrier.wait()
            ids = []
            while (audit := claim_next()) is not None:
                ids.append(audit.pk)
            return ids
        finally:
            connections.close_all()
    with ThreadPoolExecutor(max_workers=6) as pool:
        claimed = [pk for group in pool.map(attempt, range(6)) for pk in group]
    assert len(claimed) == len(set(claimed)) == 12
    assert Audit.objects.filter(state='running').count() == 12


def test_postgres_metrics_do_not_lose_increments():
    require_postgres()
    from monitoring.service import record
    from monitoring.models import DailyMetric
    barrier = Barrier(8)
    def attempt(_):
        connections.close_all()
        try:
            barrier.wait()
            for _ in range(10):
                record('concurrency.fixture', 0.5)
        finally:
            connections.close_all()
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(attempt, range(8)))
    metric = DailyMetric.objects.get(key='concurrency.fixture')
    assert metric.count == 80 and metric.total_seconds == 40
