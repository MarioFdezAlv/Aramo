from django.db import transaction
from django.db.models import F
from django.utils import timezone
from .models import DailyMetric


def record(key: str, seconds: float = 0):
    with transaction.atomic():
        metric, _ = DailyMetric.objects.get_or_create(date=timezone.now().date(), key=key)
        DailyMetric.objects.filter(pk=metric.pk).update(
            count=F('count') + 1, total_seconds=F('total_seconds') + seconds)
