from rest_framework import serializers

from .models import Patient


class PatientListSerializer(serializers.ModelSerializer):
    """Serialize a patient row for list responses."""

    class Meta:
        model = Patient
        fields = [
            'id', 'patient_code', 'full_name', 'age', 'sex', 'phone',
            'risk_flag', 'is_synthetic', 'created_at',
        ]
        read_only_fields = fields


class PatientVisitSummarySerializer(serializers.Serializer):
    """Compact visit row embedded in the patient detail response."""

    id = serializers.IntegerField(read_only=True)
    visit_code = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    arrival_time = serializers.DateTimeField(read_only=True)
    service_lane_code = serializers.SerializerMethodField()

    def get_service_lane_code(self, visit):
        return visit.service_lane.code if visit.service_lane_id else None


class PatientDetailSerializer(PatientListSerializer):
    """Patient detail including the patient's visits."""

    visits = PatientVisitSummarySerializer(many=True, read_only=True)

    class Meta(PatientListSerializer.Meta):
        fields = PatientListSerializer.Meta.fields + ['notes', 'visits']
        read_only_fields = fields


class PatientCreateSerializer(serializers.Serializer):
    """Validate the request body for registering a synthetic patient."""

    full_name = serializers.CharField(max_length=150)
    age = serializers.IntegerField(min_value=1)
    sex = serializers.ChoiceField(
        choices=Patient.Sex.choices, required=False,
        default=Patient.Sex.UNSPECIFIED,
    )
    phone = serializers.CharField(
        max_length=20, required=False, allow_blank=True, default='',
    )
    risk_flag = serializers.BooleanField(required=False, default=False)
    notes = serializers.CharField(required=False, allow_blank=True, default='')
