from django.contrib.auth import get_user_model

from rest_framework import serializers

from catalog.models import Department, ServiceLane

from .models import (
    ClassificationResult, DiagnosticStep, QueueEntry, StaffOverride,
    VisitFlowPlan, WaitTimeEstimate,
)

User = get_user_model()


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


class DiagnosticStepSerializer(serializers.ModelSerializer):
    """Serialize one flow-plan step, standalone or nested in a plan."""

    visit = serializers.IntegerField(source='flow_plan.visit_id', read_only=True)
    visit_code = serializers.CharField(source='flow_plan.visit.visit_code',
                                       read_only=True)
    department = DepartmentSummarySerializer(read_only=True)

    class Meta:
        model = DiagnosticStep
        fields = [
            'id', 'flow_plan', 'visit', 'visit_code', 'sequence', 'step_type',
            'label', 'department', 'status', 'expected_minutes', 'started_at',
            'completed_at',
        ]
        read_only_fields = fields


class VisitFlowPlanSerializer(serializers.ModelSerializer):
    """Serialize a flow plan with its ordered steps."""

    visit_code = serializers.CharField(source='visit.visit_code', read_only=True)
    steps = DiagnosticStepSerializer(many=True, read_only=True)

    class Meta:
        model = VisitFlowPlan
        fields = [
            'id', 'visit', 'visit_code', 'method', 'total_expected_minutes',
            'is_current', 'generated_at', 'steps',
        ]
        read_only_fields = fields


class FlowPlanRequestSerializer(serializers.Serializer):
    """Validate the request body of the flow-plan endpoint."""

    replace_existing = serializers.BooleanField(required=False, default=True)


class AdvanceStepRequestSerializer(serializers.Serializer):
    """Validate the request body of the step-advance endpoint."""

    status = serializers.ChoiceField(choices=DiagnosticStep.Status.choices)


class StaffSummarySerializer(serializers.ModelSerializer):
    """Compact staff-user representation for embedding in API responses."""

    class Meta:
        model = User
        fields = ['id', 'username']
        read_only_fields = fields


class StaffOverrideSerializer(serializers.ModelSerializer):
    """Serialize a recorded staff accept/override decision."""

    visit_code = serializers.CharField(source='visit.visit_code', read_only=True)
    staff = StaffSummarySerializer(read_only=True)

    class Meta:
        model = StaffOverride
        fields = [
            'id', 'visit', 'visit_code', 'override_type', 'decision_type',
            'system_recommendation', 'staff_decision', 'reason', 'applied',
            'applied_at', 'staff', 'related_classification',
            'related_wait_estimate', 'related_flow_plan', 'related_step',
            'created_at',
        ]
        read_only_fields = fields


class StaffOverrideCreateSerializer(serializers.Serializer):
    """Validate the request body of the override-creation endpoint."""

    override_type = serializers.ChoiceField(
        choices=StaffOverride.OverrideType.choices,
    )
    decision_type = serializers.ChoiceField(
        choices=StaffOverride.DecisionType.choices,
    )
    system_recommendation = serializers.JSONField()
    staff_decision = serializers.JSONField()
    reason = serializers.CharField()
    apply_decision = serializers.BooleanField(required=False, default=True)
    related_classification = serializers.PrimaryKeyRelatedField(
        queryset=ClassificationResult.objects.all(), required=False,
        allow_null=True,
    )
    related_wait_estimate = serializers.PrimaryKeyRelatedField(
        queryset=WaitTimeEstimate.objects.all(), required=False,
        allow_null=True,
    )
    related_flow_plan = serializers.PrimaryKeyRelatedField(
        queryset=VisitFlowPlan.objects.all(), required=False, allow_null=True,
    )
    related_step = serializers.PrimaryKeyRelatedField(
        queryset=DiagnosticStep.objects.all(), required=False, allow_null=True,
    )

    @staticmethod
    def _validate_snapshot(value, label):
        if not isinstance(value, dict) or not value:
            raise serializers.ValidationError(
                f'{label} must be a non-empty object.'
            )
        return value

    def validate_system_recommendation(self, value):
        return self._validate_snapshot(value, 'system_recommendation')

    def validate_staff_decision(self, value):
        return self._validate_snapshot(value, 'staff_decision')
