from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """
    Audit logs should never be edited after creation.
    All fields are read-only and add/change permissions are removed.
    """
    list_display    = ('actor', 'action', 'target_model', 'target_id', 'created_at')
    list_filter     = ('action', 'target_model', 'created_at')
    search_fields   = (
        'actor__username', 'actor__email',
        'action', 'target_model', 'description',
    )
    ordering        = ('-created_at',)
    readonly_fields = ('actor', 'action', 'target_model', 'target_id',
                       'description', 'metadata', 'created_at')

    def has_add_permission(self, request):
        """Audit logs are created only via code, not via the admin UI."""
        return False

    def has_change_permission(self, request, obj=None):
        """Audit logs must never be edited."""
        return False
