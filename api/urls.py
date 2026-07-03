from django.urls import path

from catalog.api import (
    DepartmentListView, ProviderListView, ServiceLaneListView,
)
from dashboard.api import DashboardStatsView
from patients.api import PatientDetailView, PatientListCreateView
from visits.api import (
    AdvanceDiagnosticStepView,
    ClassifyVisitView,
    DiagnosticStepListView,
    GenerateFlowPlanView,
    MarkVisitWaitingView,
    OrderedQueueView,
    RecalculatePriorityView,
    StaffOverrideView,
    VisitDetailView,
    VisitListCreateView,
    WaitEstimateView,
)

from .auth import LoginView, LogoutView, csrf_view
from .views import CurrentUserView, health_view

app_name = 'api'

urlpatterns = [
    path('health/', health_view, name='health'),

    # Authentication
    path('auth/csrf/', csrf_view, name='auth_csrf'),
    path('auth/login/', LoginView.as_view(), name='auth_login'),
    path('auth/logout/', LogoutView.as_view(), name='auth_logout'),
    path('auth/me/', CurrentUserView.as_view(), name='current_user'),

    # Catalog reference data
    path('departments/', DepartmentListView.as_view(), name='departments'),
    path('service-lanes/', ServiceLaneListView.as_view(), name='service_lanes'),
    path('providers/', ProviderListView.as_view(), name='providers'),

    # Patients
    path('patients/', PatientListCreateView.as_view(), name='patients'),
    path('patients/<int:pk>/', PatientDetailView.as_view(),
         name='patient_detail'),

    # Queue and visits
    path('queue/', OrderedQueueView.as_view(), name='queue'),
    path('visits/', VisitListCreateView.as_view(), name='visits'),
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
    path('visits/<int:visit_id>/mark-waiting/',
         MarkVisitWaitingView.as_view(), name='mark_visit_waiting'),
    path('visits/<int:pk>/', VisitDetailView.as_view(), name='visit_detail'),

    # Diagnostic steps
    path('diagnostic-steps/', DiagnosticStepListView.as_view(),
         name='diagnostic_steps'),
    path('diagnostic-steps/<int:step_id>/advance/',
         AdvanceDiagnosticStepView.as_view(), name='advance_step'),

    # Dashboard
    path('dashboard/stats/', DashboardStatsView.as_view(), name='dashboard_stats'),
]
