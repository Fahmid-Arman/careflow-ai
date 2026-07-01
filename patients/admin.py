from django.contrib import admin

from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = (
        'patient_code', 'full_name', 'age', 'sex', 'risk_flag',
        'is_synthetic', 'created_by', 'created_at',
    )
    list_filter = ('sex', 'risk_flag', 'is_synthetic')
    search_fields = ('patient_code', 'full_name', 'phone')
    ordering = ('-created_at', 'full_name')
    readonly_fields = ('created_at', 'updated_at')
