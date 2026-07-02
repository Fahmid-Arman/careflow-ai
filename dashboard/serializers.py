from rest_framework import serializers


class DashboardStatsQuerySerializer(serializers.Serializer):
    """Validate the optional ``date`` query parameter (YYYY-MM-DD)."""

    date = serializers.DateField(required=False)
