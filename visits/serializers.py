from rest_framework import serializers

from catalog.models import ServiceLane

from .models import ClassificationResult


class ServiceLaneSummarySerializer(serializers.ModelSerializer):
    """Compact service-lane representation for embedding in API responses."""

    class Meta:
        model = ServiceLane
        fields = ['id', 'code', 'name']
        read_only_fields = fields


class ClassificationResultSerializer(serializers.ModelSerializer):
    """Serialize a classification result for the classify endpoint."""

    visit_code = serializers.CharField(source='visit.visit_code', read_only=True)
    predicted_lane = ServiceLaneSummarySerializer(read_only=True)
    confidence = serializers.FloatField(read_only=True)

    class Meta:
        model = ClassificationResult
        fields = [
            'id', 'visit', 'visit_code', 'predicted_lane', 'predicted_urgency',
            'confidence', 'method', 'model_version', 'is_current',
            'explanation', 'created_at',
        ]
        read_only_fields = fields
