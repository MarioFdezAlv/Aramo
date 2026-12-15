from datetime import timedelta
import pytest
from django.utils import timezone
from monitoring.models import DailyMetric
from monitoring.views import chart
from leads.models import Lead

pytestmark = pytest.mark.django_db


def test_dashboard_counts_and_privacy(client, django_user_model):
    user = django_user_model.objects.create_superuser(username='dashboard-test', password='test-only-password')
    client.force_login(user)
    today = timezone.now().date()
    DailyMetric.objects.create(date=today, key='requested.all', count=8)
    DailyMetric.objects.create(date=today, key='requested.dns', count=2)
    DailyMetric.objects.create(date=today, key='interest.correo', count=3)
    DailyMetric.objects.create(date=today-timedelta(days=8), key='requested.all', count=40)
    Lead.objects.create(email='test@example.invalid', service='correo', description='<script>bad()</script>', willing_to_pay=True, delete_hash='x')
    response = client.get('/admin/?days=7')
    assert response.status_code == 200
    assert response.context['totals']['requested'] == 10
    assert response.context['totals']['interest'] == 3
    assert response.context['paid'] == 1
    assert len(response.context['analysis_chart']['bars']) == 7
    assert '<script>bad()</script>' not in response.content.decode()
    assert 'personas únicas' in response.content.decode()
    assert client.get('/admin/?days=wrong').context['days'] == 30


def test_dashboard_permission(client, django_user_model):
    assert client.get('/admin/').status_code == 302
    user = django_user_model.objects.create_user(username='limited', is_staff=True)
    from django.contrib.auth.models import Permission
    user.user_permissions.add(Permission.objects.get(codename='view_dailymetric'))
    Lead.objects.create(email='private@example.invalid', service='correo', delete_hash='y')
    client.force_login(user)
    response = client.get('/admin/')
    assert response.status_code == 200
    assert b'private@example.invalid' not in response.content
    assert not response.context['has_lead_permission']


def test_chart_empty_and_geometry():
    dates = [timezone.now().date()] * 3
    empty = chart([0,0,0], dates)
    assert empty['peak'] == 0
    assert all(bar['height'] == 0 for bar in empty['bars'])
    filled = chart([1,4,0], dates)
    assert filled['total'] == 5
    assert filled['bars'][1]['height'] == 145
