from django.urls import path

from . import views

app_name = 'audit'

urlpatterns = [
    path('logs/',            views.audit_log_list_view,   name='audit_log_list'),
    path('logs/<int:pk>/',   views.audit_log_detail_view, name='audit_log_detail'),
]
