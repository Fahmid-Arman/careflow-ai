from django.contrib import admin

from .models import CaseAssignment, SupportRequest


@admin.register(SupportRequest)
class SupportRequestAdmin(admin.ModelAdmin):
    list_display    = ('subject', 'student', 'request_type', 'status', 'created_at')
    list_filter     = ('request_type', 'status', 'created_at')
    search_fields   = ('subject', 'description', 'student__username', 'student__email')
    ordering        = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')

    fieldsets = (
        ('Request Info', {'fields': ('student', 'request_type', 'subject', 'description')}),
        ('Status',       {'fields': ('status',)}),
        ('Timestamps',   {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )


@admin.register(CaseAssignment)
class CaseAssignmentAdmin(admin.ModelAdmin):
    list_display    = ('support_request', 'assigned_to', 'assigned_by', 'assigned_at')
    list_filter     = ('assigned_at', 'assigned_to')
    search_fields   = (
        'support_request__subject',
        'assigned_to__username', 'assigned_to__email',
        'assigned_by__username', 'assigned_by__email',
    )
    ordering        = ('-assigned_at',)
    readonly_fields = ('assigned_at', 'updated_at')
