from django.contrib import admin

from .models import StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    """Admin configuration for StudentProfile."""

    list_display  = ('user', 'student_id', 'department', 'year_of_study', 'phone_number')
    list_filter   = ('department', 'year_of_study')
    search_fields = ('user__username', 'user__email', 'student_id', 'department')
    ordering      = ('student_id',)
    readonly_fields = ('created_at', 'updated_at')
