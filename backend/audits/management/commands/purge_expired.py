from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from audits.models import Audit, RateBucket
from leads.models import Lead
from monitoring.models import DailyMetric


class Command(BaseCommand):
    help = 'Limpieza manual de retención; por defecto muestra recuentos sin borrar.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        now = timezone.now()
        groups = {
            'auditorías >7 días': Audit.objects.filter(created_at__lt=now - timedelta(days=7)),
            'intereses >90 días': Lead.objects.filter(created_at__lt=now - timedelta(days=90)),
            'límites caducados': RateBucket.objects.filter(expires_at__lt=now),
            'métricas >400 días': DailyMetric.objects.filter(date__lt=(now - timedelta(days=400)).date()),
        }
        for label, queryset in groups.items():
            self.stdout.write(f'{label}: {queryset.count()}')
            if options['apply']:
                queryset.delete()
