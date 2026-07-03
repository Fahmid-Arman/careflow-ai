from rest_framework import serializers

from accounts.models import User


class CurrentUserSerializer(serializers.ModelSerializer):
    """Serialize the authenticated user for the current-user endpoint."""

    role_display = serializers.CharField(source='get_role_display', read_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'role', 'role_display']
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    """Validate the request body of the session-login endpoint."""

    username = serializers.CharField()
    password = serializers.CharField(
        trim_whitespace=False, style={'input_type': 'password'},
    )
