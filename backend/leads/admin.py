from django.contrib import admin
from .models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ('id', 'service', 'created_at')
    list_filter = ('service',)
    exclude = ('delete_hash',)
    readonly_fields = ('email', 'service', 'consent_version', 'created_at')

    def has_add_permission(self, request):
        return False
