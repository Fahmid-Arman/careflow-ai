from django.urls import path

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('student/',  views.student_dashboard,  name='student_dashboard'),
    path('officer/',  views.officer_dashboard,   name='officer_dashboard'),
    path('advisor/',  views.advisor_dashboard,   name='advisor_dashboard'),
    path('reviewer/', views.reviewer_dashboard,  name='reviewer_dashboard'),
    path('admin/',    views.admin_dashboard,      name='admin_dashboard'),
]
