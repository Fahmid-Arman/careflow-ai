from django.urls import path

from .views import CurrentUserView, health_view

app_name = 'api'

urlpatterns = [
    path('health/', health_view, name='health'),
    path('auth/me/', CurrentUserView.as_view(), name='current_user'),
]
