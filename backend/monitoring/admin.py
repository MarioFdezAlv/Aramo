from django.contrib import admin
from .models import DailyMetric


@admin.register(DailyMetric)
class MetricAdmin(admin.ModelAdmin):
    list_display = ('date', 'key', 'count', 'average_seconds')
    list_filter = ('date', 'key')
    date_hierarchy = 'date'
    readonly_fields = ('date', 'key', 'count', 'total_seconds')

    @admin.display(description='Tiempo medio (s)')
    def average_seconds(self, obj):
        return round(obj.total_seconds / obj.count, 2) if obj.count else 0

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
