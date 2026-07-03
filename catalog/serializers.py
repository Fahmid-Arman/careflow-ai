from rest_framework import serializers

from visits.serializers import DepartmentSummarySerializer, StaffSummarySerializer

from .models import Department, Provider, ServiceLane


class DepartmentListSerializer(serializers.ModelSerializer):
    """Serialize a department for the catalog list endpoint."""

    class Meta:
        model = Department
        fields = [
            'id', 'code', 'name', 'floor', 'base_service_minutes',
            'parallel_capacity', 'is_active',
        ]
        read_only_fields = fields


class ServiceLaneListSerializer(serializers.ModelSerializer):
    """Serialize a service lane for the catalog list endpoint."""

    default_department = DepartmentSummarySerializer(read_only=True)

    class Meta:
        model = ServiceLane
        fields = [
            'id', 'code', 'name', 'base_priority', 'base_service_minutes',
            'requires_diagnostic_flow', 'default_department', 'is_active',
        ]
        read_only_fields = fields


class ProviderListSerializer(serializers.ModelSerializer):
    """Serialize a provider for the catalog list endpoint."""

    department = DepartmentSummarySerializer(read_only=True)
    user = StaffSummarySerializer(read_only=True)

    class Meta:
        model = Provider
        fields = [
            'id', 'display_name', 'specialization_label',
            'average_consultation_minutes', 'is_available', 'department',
            'user',
        ]
        read_only_fields = fields
