from django.urls import path

from . import views

app_name = 'appointments'

urlpatterns = [
    path('cases/<int:case_assignment_pk>/schedule/', views.schedule_appointment_view, name='schedule_appointment'),
    path('my-appointments/',                         views.my_appointments_view,      name='my_appointments'),
    path('advisor-appointments/',                    views.advisor_appointments_view, name='advisor_appointments'),
    path('all-appointments/',                        views.all_appointments_view,     name='all_appointments'),
    path('<int:pk>/',                                views.appointment_detail_view,   name='appointment_detail'),
]
