from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from visits.permissions import IsClinicStaff

from .models import Department, Provider, ServiceLane
from .serializers import (
    DepartmentListSerializer, ProviderListSerializer, ServiceLaneListSerializer,
)


class DepartmentListView(generics.ListAPIView):
    """List clinic departments for filters and intake forms."""

    permission_classes = [IsAuthenticated, IsClinicStaff]
    serializer_class = DepartmentListSerializer
    queryset = Department.objects.all()  # model ordering: active first, name


class ServiceLaneListView(generics.ListAPIView):
    """List operational service lanes."""

    permission_classes = [IsAuthenticated, IsClinicStaff]
    serializer_class = ServiceLaneListSerializer
    queryset = ServiceLane.objects.select_related('default_department')


class ProviderListView(generics.ListAPIView):
    """List providers for assignment and routing pickers."""

    permission_classes = [IsAuthenticated, IsClinicStaff]
    serializer_class = ProviderListSerializer
    queryset = Provider.objects.select_related('department', 'user')
