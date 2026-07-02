from rest_framework import serializers

from catalog.models import Department, ServiceLane

from .models import ClassificationResult, QueueEntry, WaitTimeEstimate


class ServiceLaneSummarySerializer(serializers.ModelSerializer):
    """Compact service-lane representation for embedding in API responses."""

    class Meta:
        model = ServiceLane
        fields = ['id', 'code', 'name']
        read_only_fields = fields


class DepartmentSummarySerializer(serializers.ModelSerializer):
    """Compact department representation for embedding in API responses."""

    class Meta:
        model = Department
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


class OrderedQueueItemSerializer(serializers.Serializer):
    """Serialize one entry of the ordered queue produced by the queue service."""

    queue_entry = serializers.IntegerField(source='queue_entry.id', read_only=True)
    visit = serializers.IntegerField(source='visit.id', read_only=True)
    visit_code = serializers.CharField(source='visit.visit_code', read_only=True)
    patient_code = serializers.CharField(source='visit.patient.patient_code',
                                         read_only=True)
    department = DepartmentSummarySerializer(source='queue_entry.department',
                                             read_only=True)
    service_lane = ServiceLaneSummarySerializer(source='queue_entry.service_lane',
                                                read_only=True)
    state = serializers.CharField(source='queue_entry.state', read_only=True)
    priority_score = serializers.IntegerField(source='score', read_only=True)
    tier = serializers.IntegerField(read_only=True)
    breakdown = serializers.JSONField(read_only=True)
    enqueued_at = serializers.DateTimeField(source='queue_entry.enqueued_at',
                                            read_only=True)


class WaitTimeEstimateSerializer(serializers.ModelSerializer):
    """Serialize a persisted wait-time estimate."""

    visit_code = serializers.CharField(source='visit.visit_code', read_only=True)
    department = DepartmentSummarySerializer(read_only=True)

    class Meta:
        model = WaitTimeEstimate
        fields = [
            'id', 'visit', 'visit_code', 'department', 'queue_entry',
            'queue_wait_minutes', 'service_minutes', 'total_minutes',
            'method', 'inputs', 'created_at',
        ]
        read_only_fields = fields


class WaitEstimateRequestSerializer(serializers.Serializer):
    """Validate the request body of the wait-estimate endpoint."""

    queue_entry = serializers.PrimaryKeyRelatedField(
        queryset=QueueEntry.objects.all(), required=False, allow_null=True,
    )
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), required=False, allow_null=True,
    )
    persist = serializers.BooleanField(required=False, default=True)
