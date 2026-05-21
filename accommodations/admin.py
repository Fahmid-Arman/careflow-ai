from django.contrib import admin

from .models import AccommodationRequest, ApprovalRecord


@admin.register(AccommodationRequest)
class AccommodationRequestAdmin(admin.ModelAdmin):
    list_display    = ('student', 'accommodation_type', 'reason', 'status', 'submitted_at')
    list_filter     = ('accommodation_type', 'status', 'submitted_at')
    search_fields   = (
        'student__username', 'student__email',
        'reason', 'supporting_info',
    )
    ordering        = ('-submitted_at',)
    readonly_fields = ('submitted_at', 'updated_at')

    fieldsets = (
        ('Request Info', {
            'fields': ('student', 'accommodation_type', 'reason', 'supporting_info')
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Timestamps', {
            'fields': ('submitted_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )


@admin.register(ApprovalRecord)
class ApprovalRecordAdmin(admin.ModelAdmin):
    list_display    = ('accommodation_request', 'reviewed_by', 'decision', 'decided_at')
    list_filter     = ('decision', 'decided_at')
    search_fields   = (
        'accommodation_request__student__username',
        'accommodation_request__student__email',
        'reviewed_by__username', 'reviewed_by__email',
        'decision_note',
    )
    ordering        = ('-decided_at',)
    readonly_fields = ('decided_at', 'updated_at')
