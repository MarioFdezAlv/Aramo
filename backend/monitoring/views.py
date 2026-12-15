from datetime import timedelta
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone
from leads.models import Lead
from .models import DailyMetric


def statistics(request):
    if not request.user.has_perm('monitoring.view_dailymetric'):
        raise PermissionDenied
    since = timezone.now().date() - timedelta(days=29)
    metrics = DailyMetric.objects.filter(date__gte=since)
    def count(prefix):
        return metrics.filter(key__startswith=prefix).aggregate(n=Sum('count'))['n'] or 0
    rows = [('Cargas de página (no personas únicas)', count('page.load')),
            ('Análisis solicitados', count('requested.')),
            ('Análisis completados', count('completed.')),
            ('Análisis fallidos', count('failed.')),
            ('Intereses registrados', count('interest.'))]
    if request.user.has_perm('leads.view_lead'):
        rows.append(('Solicitudes conservadas con interés en pagar',
                     Lead.objects.filter(created_at__date__gte=since, willing_to_pay=True).count()))
    return render(request, 'admin/statistics.html', {
        **admin.site.each_context(request), 'title': 'Estadísticas · últimos 30 días',
        'rows': rows, 'daily': metrics.filter(key__in=['page.load', 'requested.all', 'completed.all']).order_by('-date', 'key'),
    })
