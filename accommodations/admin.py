from django.contrib import admin

from .models import AccommodationRequest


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
