from datetime import timedelta
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.shortcuts import render
from django.utils import timezone
from leads.models import Lead
from .models import DailyMetric

SERVICES = {'correo': 'Correo', 'spf': 'SPF', 'dkim': 'DKIM', 'dmarc': 'DMARC',
            'tls': 'Certificados', 'dns': 'DNS', 'cabeceras': 'Web', 'integral': 'Revisión general'}


def chart(values, dates):
    peak = max(values, default=0)
    width = 720 / len(values)
    bars = [{'x': round(40 + i * width, 2), 'y': round(175 - (v / peak * 145 if peak else 0), 2),
             'height': round(v / peak * 145 if peak else 0, 2), 'width': round(max(2, width - 3), 2),
             'value': v, 'date': date} for i, (v, date) in enumerate(zip(values, dates))]
    return {'bars': bars, 'peak': peak, 'total': sum(values), 'first': dates[0], 'last': dates[-1]}


def statistics(request):
    if not request.user.has_perm('monitoring.view_dailymetric'):
        raise PermissionDenied
    days = {'7': 7, '30': 30, '90': 90}.get(request.GET.get('days'), 30)
    today = timezone.now().date()
    since = today - timedelta(days=days - 1)
    dates = [since + timedelta(days=i) for i in range(days)]
    counts = {key: dict.fromkeys(dates, 0) for key in ('requested', 'completed', 'failed', 'interest')}
    for metric in DailyMetric.objects.filter(date__range=(since, today)):
        key = metric.key.split('.')[0]
        if key in counts:
            counts[key][metric.date] += metric.count
    totals = {key: sum(values.values()) for key, values in counts.items()}
    may_see_leads = request.user.has_perm('leads.view_lead')
    leads = Lead.objects.filter(created_at__date__range=(since, today)) if may_see_leads else Lead.objects.none()
    services = list(leads.values('service').annotate(count=Count('id')).order_by('-count', 'service'))
    for service in services:
        service['label'] = SERVICES.get(service['service'], service['service'])
    return render(request, 'admin/statistics.html', {
        **admin.site.each_context(request), 'title': 'De un vistazo', 'days': days, 'since': since, 'today': today,
        'totals': totals, 'paid': leads.filter(willing_to_pay=True).count(),
        'analysis_chart': chart(list(counts['requested'].values()), dates),
        'interest_chart': chart(list(counts['interest'].values()), dates),
        'daily': [{'date': date, 'analyses': counts['requested'][date], 'interest': counts['interest'][date]} for date in reversed(dates)],
        'latest': leads.order_by('-created_at')[:5], 'services': services,
        'has_lead_permission': may_see_leads,
    })
