from django.contrib import admin

from .models import Department, Provider, ServiceLane


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'name', 'floor', 'base_service_minutes',
        'parallel_capacity', 'is_active',
    )
    list_filter = ('is_active',)
    search_fields = ('code', 'name')
    ordering = ('-is_active', 'name')


@admin.register(ServiceLane)
class ServiceLaneAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'name', 'base_priority', 'base_service_minutes',
        'requires_diagnostic_flow', 'is_active',
    )
    list_filter = ('is_active', 'requires_diagnostic_flow')
    search_fields = ('code', 'name')
    ordering = ('-base_priority', 'name')


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    list_display = (
        '__str__', 'user', 'department', 'is_available',
        'average_consultation_minutes', 'max_daily_visits',
    )
    list_filter = ('is_available', 'department')
    search_fields = ('display_name', 'user__username', 'specialization_label')
    ordering = ('department__name', 'display_name')
