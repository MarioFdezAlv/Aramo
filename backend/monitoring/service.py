from django.db import transaction
from django.utils import timezone
from .models import DailyMetric


def record(key: str, seconds: float = 0):
    with transaction.atomic():
        metric, _ = DailyMetric.objects.select_for_update().get_or_create(date=timezone.now().date(), key=key)
        metric.count += 1
        metric.total_seconds += seconds
        metric.save(update_fields=['count', 'total_seconds'])
