from django.contrib import admin
from django.urls import path, include

from dashboard.views import home_view

urlpatterns = [
    # Landing page
    path('', home_view, name='home'),

    # Django built-in admin panel
    path('admin/', admin.site.urls),

    # Authentication: /accounts/register/, /accounts/login/, /accounts/logout/
    path('accounts/', include('accounts.urls')),

    # Audit logs: /audit/logs/, etc.
    path('audit/', include('audit.urls')),

    # REST API (versioned): /api/v1/health/, /api/v1/queue/, etc.
    path('api/v1/', include('api.urls')),
]
