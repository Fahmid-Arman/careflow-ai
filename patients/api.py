from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q

from rest_framework import generics, status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from visits.permissions import IsClinicStaff

from .models import Patient
from .permissions import CanRegisterPatient
from .serializers import (
    PatientCreateSerializer, PatientDetailSerializer, PatientListSerializer,
)
from .services import PatientService


class PatientListCreateView(generics.ListAPIView):
    """List synthetic patients (with search) and register new ones."""

    serializer_class = PatientListSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated(), CanRegisterPatient()]
        return [IsAuthenticated(), IsClinicStaff()]

    def get_queryset(self):
        queryset = Patient.objects.all()  # model ordering: newest first
        query = self.request.query_params.get('q')
        if query:
            queryset = queryset.filter(
                Q(full_name__icontains=query)
                | Q(patient_code__icontains=query)
            )
        return queryset

    def post(self, request):
        serializer = PatientCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            patient = PatientService.create_patient(
                created_by=request.user, **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(getattr(exc, 'message_dict', exc.messages))
        return Response(
            PatientListSerializer(patient).data, status=status.HTTP_201_CREATED,
        )


class PatientDetailView(generics.RetrieveAPIView):
    """Patient detail including the patient's visit history."""

    permission_classes = [IsAuthenticated, IsClinicStaff]
    serializer_class = PatientDetailSerializer
    queryset = Patient.objects.prefetch_related('visits__service_lane')
