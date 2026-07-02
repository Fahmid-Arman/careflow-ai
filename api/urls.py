from django.urls import path

from dashboard.api import DashboardStatsView
from visits.api import (
    AdvanceDiagnosticStepView,
    ClassifyVisitView,
    GenerateFlowPlanView,
    OrderedQueueView,
    RecalculatePriorityView,
    StaffOverrideView,
    WaitEstimateView,
)

from .views import CurrentUserView, health_view

app_name = 'api'

urlpatterns = [
    path('health/', health_view, name='health'),
    path('auth/me/', CurrentUserView.as_view(), name='current_user'),
    path('queue/', OrderedQueueView.as_view(), name='queue'),
    path('visits/<int:visit_id>/classify/', ClassifyVisitView.as_view(),
         name='classify_visit'),
    path('visits/<int:visit_id>/recalculate-priority/',
         RecalculatePriorityView.as_view(), name='recalculate_priority'),
    path('visits/<int:visit_id>/wait-estimate/',
         WaitEstimateView.as_view(), name='wait_estimate'),
    path('visits/<int:visit_id>/flow-plan/',
         GenerateFlowPlanView.as_view(), name='flow_plan'),
    path('visits/<int:visit_id>/overrides/',
         StaffOverrideView.as_view(), name='visit_overrides'),
    path('diagnostic-steps/<int:step_id>/advance/',
         AdvanceDiagnosticStepView.as_view(), name='advance_step'),
    path('dashboard/stats/', DashboardStatsView.as_view(), name='dashboard_stats'),
]
