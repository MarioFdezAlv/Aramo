from django.db import models


class DailyMetric(models.Model):
    date = models.DateField()
    key = models.CharField(max_length=100)
    count = models.PositiveIntegerField(default=0)
    total_seconds = models.FloatField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['date', 'key'], name='unique_daily_metric')]
