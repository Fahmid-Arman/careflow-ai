from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display    = ('student', 'advisor', 'scheduled_date', 'scheduled_time', 'status', 'case_assignment')
    list_filter     = ('status', 'scheduled_date', 'advisor')
    search_fields   = (
        'student__username', 'student__email',
        'advisor__username', 'advisor__email',
        'location',
    )
    ordering        = ('-scheduled_date', '-scheduled_time')
    readonly_fields = ('created_at', 'updated_at')

    fieldsets = (
        ('Appointment Info', {
            'fields': ('case_assignment', 'student', 'advisor', 'location')
        }),
        ('Schedule', {
            'fields': ('scheduled_date', 'scheduled_time', 'status')
        }),
        ('Notes', {
            'fields': ('notes',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
