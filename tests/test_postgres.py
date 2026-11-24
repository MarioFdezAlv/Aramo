"""Real PostgreSQL checks, skipped only in the lightweight SQLite test run."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connection, connections
from django.test import RequestFactory
from rest_framework.test import APIClient

from audits.models import Audit, Gate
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


def test_postgres_queue_admission_is_atomic():
    require_postgres()
    Gate.objects.get_or_create(pk=1)
    Audit.objects.bulk_create([Audit(domain='example.com') for _ in range(19)])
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


def test_postgres_worker_lock_is_exclusive():
    require_postgres()
    import psycopg
    config = connection.get_connection_params()
    with psycopg.connect(**config) as a, psycopg.connect(**config) as b:
        assert a.execute('SELECT pg_try_advisory_lock(74023519)').fetchone()[0]
        assert not b.execute('SELECT pg_try_advisory_lock(74023519)').fetchone()[0]
        a.execute('SELECT pg_advisory_unlock(74023519)')
        assert b.execute('SELECT pg_try_advisory_lock(74023519)').fetchone()[0]
