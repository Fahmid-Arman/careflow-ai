from django.contrib import admin

from .models import (
    ClassificationResult, PatientVisit, QueueEntry, WaitTimeEstimate,
)


@admin.register(PatientVisit)
class PatientVisitAdmin(admin.ModelAdmin):
    list_display = (
        'visit_code', 'patient', 'visit_type', 'status', 'service_lane',
        'department', 'assigned_provider', 'priority_score', 'arrival_time',
    )
    list_filter = ('status', 'visit_type', 'urgency_hint', 'risk_flag',
                   'department', 'service_lane')
    search_fields = ('visit_code', 'patient__patient_code', 'patient__full_name')
    ordering = ('-arrival_time',)
    autocomplete_fields = ('patient', 'service_lane', 'department',
                           'assigned_provider', 'created_by')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(ClassificationResult)
class ClassificationResultAdmin(admin.ModelAdmin):
    list_display = (
        'visit', 'predicted_lane', 'predicted_urgency', 'confidence',
        'method', 'model_version', 'is_current', 'created_at',
    )
    list_filter = ('method', 'is_current', 'predicted_urgency', 'predicted_lane')
    search_fields = ('visit__visit_code', 'predicted_lane__code')
    ordering = ('-created_at',)
    autocomplete_fields = ('visit', 'predicted_lane', 'created_by')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(QueueEntry)
class QueueEntryAdmin(admin.ModelAdmin):
    list_display = (
        'visit', 'department', 'service_lane', 'assigned_provider',
        'state', 'priority_score', 'enqueued_at',
    )
    list_filter = ('state', 'department', 'service_lane')
    search_fields = ('visit__visit_code', 'department__code')
    ordering = ('-enqueued_at',)
    autocomplete_fields = ('visit', 'department', 'service_lane', 'assigned_provider')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(WaitTimeEstimate)
class WaitTimeEstimateAdmin(admin.ModelAdmin):
    list_display = (
        'visit', 'department', 'queue_wait_minutes', 'service_minutes',
        'total_minutes', 'method', 'created_at',
    )
    list_filter = ('method', 'department')
    search_fields = ('visit__visit_code', 'department__code')
    ordering = ('-created_at',)
    autocomplete_fields = ('visit', 'department', 'queue_entry', 'created_by')
    readonly_fields = ('created_at', 'updated_at')
