from django.urls import path

from . import views

app_name = 'cases'

urlpatterns = [
    path('submit/',                     views.submit_support_request_view, name='submit'),
    path('my-requests/',                views.my_support_requests_view,    name='my_support_requests'),
    path('requests/<int:pk>/',          views.support_request_detail_view, name='detail'),
    path('all-requests/',               views.all_support_requests_view,   name='all_requests'),
    path('requests/<int:pk>/assign/',   views.assign_case_view,            name='assign_case'),
    path('assigned-cases/',             views.assigned_cases_view,         name='assigned_cases'),
]
