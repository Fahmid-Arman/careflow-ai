from django.urls import path

from visits.api import (
    ClassifyVisitView,
    OrderedQueueView,
    RecalculatePriorityView,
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
]
