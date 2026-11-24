import json
from django.core.management.base import BaseCommand
from django.db.models import Sum
from django.db.models.functions import TruncMonth, TruncWeek
from monitoring.models import DailyMetric


class Command(BaseCommand):
    help = 'Exporta estadísticas agregadas semanales o mensuales, sin datos personales.'

    def add_arguments(self, parser):
        parser.add_argument('--period', choices=['week', 'month'], default='week')

    def handle(self, *args, **options):
        trunc = TruncWeek if options['period'] == 'week' else TruncMonth
        rows = DailyMetric.objects.annotate(period=trunc('date')).values('period', 'key').annotate(
            count_sum=Sum('count'), seconds_sum=Sum('total_seconds')).order_by('period', 'key')
        self.stdout.write(json.dumps(list(rows), default=str, ensure_ascii=False, indent=2))
