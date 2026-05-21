from django.urls import path

from . import views

app_name = 'students'

urlpatterns = [
    path('profile/',      views.profile_detail_view,           name='profile_detail'),
    path('profile/edit/', views.profile_create_or_update_view, name='profile_edit'),
]
