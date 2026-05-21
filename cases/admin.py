from django.contrib import admin

from .models import SupportRequest


@admin.register(SupportRequest)
class SupportRequestAdmin(admin.ModelAdmin):
    """Admin configuration for SupportRequest."""

    list_display   = ('subject', 'student', 'request_type', 'status', 'created_at')
    list_filter    = ('request_type', 'status', 'created_at')
    search_fields  = ('subject', 'description', 'student__username', 'student__email')
    ordering       = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')

    fieldsets = (
        ('Request Info', {
            'fields': ('student', 'request_type', 'subject', 'description')
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
