from django.contrib import admin
from django.urls import path, include

from dashboard.views import home_redirect_view

urlpatterns = [
    # Home redirect
    path('', home_redirect_view, name='home'),

    # Django built-in admin panel
    path('admin/', admin.site.urls),

    # Authentication: /accounts/register/, /accounts/login/, /accounts/logout/
    path('accounts/', include('accounts.urls')),

    # Dashboards: /dashboard/student/, /dashboard/officer/, etc.
    path('dashboard/', include('dashboard.urls')),

    # Student profiles: /students/profile/, /students/profile/edit/
    path('students/', include('students.urls')),

    # Support requests: /cases/submit/, /cases/my-requests/, etc.
    path('cases/', include('cases.urls')),

    # Appointments: /appointments/my-appointments/, etc.
    path('appointments/', include('appointments.urls')),

    # Accommodation requests: /accommodations/submit/, etc.
    path('accommodations/', include('accommodations.urls')),

    # Audit logs: /audit/logs/, etc.
    path('audit/', include('audit.urls')),

    # REST API (versioned): /api/v1/health/, /api/v1/auth/me/
    path('api/v1/', include('api.urls')),
]
