from django.urls import path

from . import views

app_name = 'accommodations'

urlpatterns = [
    path('submit/',              views.submit_accommodation_request_view, name='submit_accommodation'),
    path('my-requests/',         views.my_accommodation_requests_view,    name='my_accommodations'),
    path('requests/<int:pk>/',   views.accommodation_request_detail_view, name='accommodation_detail'),
    path('all-requests/',        views.all_accommodation_requests_view,   name='all_accommodations'),
    path('requests/<int:pk>/review/', views.review_accommodation_request_view, name='review_accommodation'),
]
