from django.contrib import admin
from .models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ('email', 'service', 'willing_to_pay', 'created_at')
    search_fields = ('email', 'description')
    list_per_page = 25
    ordering = ('-created_at',)
    list_filter = ('service', 'willing_to_pay', 'created_at')
    exclude = ('delete_hash',)
    readonly_fields = ('email', 'service', 'description', 'willing_to_pay', 'consent_version', 'created_at')

    def has_add_permission(self, request):
        return False
