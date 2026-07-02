from django.urls import path

from visits.api import ClassifyVisitView

from .views import CurrentUserView, health_view

app_name = 'api'

urlpatterns = [
    path('health/', health_view, name='health'),
    path('auth/me/', CurrentUserView.as_view(), name='current_user'),
    path('visits/<int:visit_id>/classify/', ClassifyVisitView.as_view(),
         name='classify_visit'),
]
