from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import PatientVisit
from .permissions import IsClinicStaff
from .serializers import ClassificationResultSerializer
from .services import ClassificationService


class ClassifyVisitView(APIView):
    """Run service-lane classification for a visit and return the result."""

    permission_classes = [IsAuthenticated, IsClinicStaff]

    def post(self, request, visit_id):
        visit = get_object_or_404(PatientVisit, pk=visit_id)
        try:
            result = ClassificationService.classify_visit(
                visit, created_by=request.user,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages)
        serializer = ClassificationResultSerializer(result)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
