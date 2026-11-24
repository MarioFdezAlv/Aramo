from django.contrib import admin
from .models import Audit


@admin.register(Audit)
class AuditAdmin(admin.ModelAdmin):
    list_display = ('id', 'tool', 'state', 'cached', 'created_at', 'finished_at')
    list_filter = ('state', 'tool', 'cached')
    readonly_fields = [field.name for field in Audit._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
