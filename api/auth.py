from django.contrib.auth import authenticate, login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import CurrentUserSerializer, LoginSerializer


@ensure_csrf_cookie
@api_view(['GET'])
@permission_classes([AllowAny])
def csrf_view(request):
    """Set the CSRF cookie so the SPA can send CSRF-protected requests."""
    return Response({'detail': 'CSRF cookie set'})


@method_decorator(csrf_protect, name='dispatch')
class LoginView(APIView):
    """Establish a session for a staff user.

    CSRF is enforced even for this anonymous request: the SPA must first call
    the csrf endpoint and send the token back, which blocks login CSRF.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            request,
            username=serializer.validated_data['username'],
            password=serializer.validated_data['password'],
        )
        if user is None:
            raise DRFValidationError(
                {'non_field_errors': ['Invalid username or password.']}
            )

        login(request, user)
        return Response(CurrentUserSerializer(user).data)


class LogoutView(APIView):
    """End the authenticated user's session."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)
