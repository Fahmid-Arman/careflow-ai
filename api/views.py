from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import CurrentUserSerializer


@api_view(['GET'])
@permission_classes([AllowAny])
def health_view(request):
    """Public health check confirming the API is reachable."""
    return Response({'status': 'ok', 'service': 'careflow-ai'})


class CurrentUserView(APIView):
    """Return the profile of the currently authenticated user."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = CurrentUserSerializer(request.user)
        return Response(serializer.data)
