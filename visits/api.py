from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError as DRFValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Department, ServiceLane

from .models import (
    DiagnosticStep, PatientVisit, QueueEntry, StaffOverride, WaitTimeEstimate,
)
from .permissions import (
    CanAdvanceDiagnosticStep,
    CanClassifyVisit,
    CanCreateStaffOverride,
    CanEstimateWaitTime,
    CanGenerateFlowPlan,
    CanMarkVisitWaiting,
    CanRecalculatePriority,
    CanRegisterVisit,
    IsClinicStaff,
    resolve_override_step,
    role_may_act_on_step_type,
)
from .serializers import (
    AdvanceStepRequestSerializer,
    ClassificationResultSerializer,
    DepartmentSummarySerializer,
    DiagnosticStepSerializer,
    FlowPlanRequestSerializer,
    MarkWaitingRequestSerializer,
    OrderedQueueItemSerializer,
    QueueEntrySummarySerializer,
    StaffOverrideCreateSerializer,
    StaffOverrideSerializer,
    VisitCreateSerializer,
    VisitDetailSerializer,
    VisitFlowPlanSerializer,
    VisitListSerializer,
    WaitEstimateRequestSerializer,
    WaitTimeEstimateSerializer,
)
from .services import (
    ClassificationService, DiagnosticFlowService, OverrideService,
    PriorityQueueService, VisitService, WaitTimeService,
)


class ClassifyVisitView(APIView):
    """Run service-lane classification for a visit and return the result."""

    permission_classes = [IsAuthenticated, CanClassifyVisit]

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


class OrderedQueueView(APIView):
    """Return the active queue in deterministic service order."""

    permission_classes = [IsAuthenticated, IsClinicStaff]

    def get(self, request):
        department = self._resolve(Department, request.query_params.get('department'))
        service_lane = self._resolve(ServiceLane, request.query_params.get('service_lane'))

        include_states = None
        state = request.query_params.get('state')
        if state:
            valid_states = {value for value, _ in QueueEntry.State.choices}
            if state not in valid_states:
                raise DRFValidationError({'state': f"Invalid state '{state}'."})
            include_states = [state]

        items = PriorityQueueService.get_ordered_queue(
            department=department,
            service_lane=service_lane,
            include_states=include_states,
        )
        serializer = OrderedQueueItemSerializer(items, many=True)
        return Response({'count': len(items), 'results': serializer.data})

    @staticmethod
    def _resolve(model, value):
        """Resolve a query parameter as a primary key or a unique code."""
        if value in (None, ''):
            return None
        if value.isdigit():
            return get_object_or_404(model, pk=int(value))
        return get_object_or_404(model, code=value)


class RecalculatePriorityView(APIView):
    """Recalculate and persist the priority score for a visit."""

    permission_classes = [IsAuthenticated, CanRecalculatePriority]

    def post(self, request, visit_id):
        visit = get_object_or_404(PatientVisit, pk=visit_id)
        try:
            result = PriorityQueueService.recalculate_visit_priority(
                visit, actor=request.user,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages)
        return Response({
            'visit': visit.pk,
            'visit_code': visit.visit_code,
            'priority_score': result['score'],
            'tier': result['tier'],
            'breakdown': result['breakdown'],
        })


class WaitEstimateView(APIView):
    """Generate a wait-time estimate for a visit."""

    permission_classes = [IsAuthenticated, CanEstimateWaitTime]

    def post(self, request, visit_id):
        visit = get_object_or_404(PatientVisit, pk=visit_id)
        request_serializer = WaitEstimateRequestSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        params = request_serializer.validated_data

        try:
            outcome = WaitTimeService.estimate_wait_time(
                visit,
                department=params.get('department'),
                queue_entry=params.get('queue_entry'),
                created_by=request.user,
                persist=params.get('persist', True),
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages)

        if isinstance(outcome, WaitTimeEstimate):
            serializer = WaitTimeEstimateSerializer(outcome)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        # persist=False: same shape without a database row.
        queue_entry = outcome['queue_entry']
        data = {
            'id': None,
            'visit': visit.pk,
            'visit_code': visit.visit_code,
            'department': DepartmentSummarySerializer(outcome['department']).data,
            'queue_entry': queue_entry.pk if queue_entry else None,
            'queue_wait_minutes': outcome['queue_wait_minutes'],
            'service_minutes': outcome['service_minutes'],
            'total_minutes': outcome['total_minutes'],
            'method': outcome['method'],
            'inputs': outcome['inputs'],
            'created_at': None,
        }
        return Response(data, status=status.HTTP_200_OK)


class GenerateFlowPlanView(APIView):
    """Generate (or regenerate) the operational flow plan for a visit."""

    permission_classes = [IsAuthenticated, CanGenerateFlowPlan]

    def post(self, request, visit_id):
        visit = get_object_or_404(PatientVisit, pk=visit_id)
        request_serializer = FlowPlanRequestSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)

        try:
            plan = DiagnosticFlowService.generate_flow_plan(
                visit,
                generated_by=request.user,
                replace_existing=request_serializer.validated_data['replace_existing'],
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages)

        serializer = VisitFlowPlanSerializer(plan)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class AdvanceDiagnosticStepView(APIView):
    """Advance one flow-plan step through its status lifecycle."""

    permission_classes = [IsAuthenticated, CanAdvanceDiagnosticStep]

    def post(self, request, step_id):
        step = get_object_or_404(
            DiagnosticStep.objects.select_related(
                'flow_plan__visit', 'flow_plan__visit__assigned_provider',
            ),
            pk=step_id,
        )
        # Object-level check: step type and (for providers) step ownership.
        self.check_object_permissions(request, step)
        request_serializer = AdvanceStepRequestSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)

        try:
            step = DiagnosticFlowService.advance_step(
                step,
                request_serializer.validated_data['status'],
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages)

        serializer = DiagnosticStepSerializer(step)
        return Response(serializer.data, status=status.HTTP_200_OK)


class StaffOverrideView(APIView):
    """Record staff accept/override decisions and list a visit's history.

    POST permissions depend on the requested override_type; GET is open to any
    clinic staff role.
    """

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated(), CanCreateStaffOverride()]
        return [IsAuthenticated(), IsClinicStaff()]

    def post(self, request, visit_id):
        visit = get_object_or_404(PatientVisit, pk=visit_id)
        request_serializer = StaffOverrideCreateSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        params = request_serializer.validated_data

        # STEP_STATUS overrides carry the same step-type restriction as the
        # step-advance endpoint. An unresolvable step is left to the service to
        # reject with a 400.
        if params['override_type'] == StaffOverride.OverrideType.STEP_STATUS:
            step = resolve_override_step(params)
            if step is not None and not role_may_act_on_step_type(
                    request.user.role, step.step_type):
                raise PermissionDenied(
                    'Your role may not act on this step type.'
                )

        try:
            override = OverrideService.record_decision(
                visit=visit,
                staff=request.user,
                override_type=params['override_type'],
                decision_type=params['decision_type'],
                system_recommendation=params['system_recommendation'],
                staff_decision=params['staff_decision'],
                reason=params['reason'],
                apply_decision=params['apply_decision'],
                related_classification=params.get('related_classification'),
                related_wait_estimate=params.get('related_wait_estimate'),
                related_flow_plan=params.get('related_flow_plan'),
                related_step=params.get('related_step'),
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages)

        serializer = StaffOverrideSerializer(override)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def get(self, request, visit_id):
        visit = get_object_or_404(PatientVisit, pk=visit_id)
        overrides = (
            StaffOverride.objects
            .filter(visit=visit)
            .select_related('staff', 'visit')
        )
        serializer = StaffOverrideSerializer(overrides, many=True)
        return Response({'count': overrides.count(), 'results': serializer.data})


class VisitListCreateView(generics.ListAPIView):
    """List patient visits (with filters) and register new ones."""

    serializer_class = VisitListSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated(), CanRegisterVisit()]
        return [IsAuthenticated(), IsClinicStaff()]

    def get_queryset(self):
        queryset = PatientVisit.objects.select_related(
            'patient', 'service_lane', 'department',
        )  # model ordering: newest arrival first

        params = self.request.query_params
        visit_status = params.get('status')
        if visit_status:
            valid_statuses = {value for value, _ in PatientVisit.Status.choices}
            if visit_status not in valid_statuses:
                raise DRFValidationError(
                    {'status': f"Invalid status '{visit_status}'."}
                )
            queryset = queryset.filter(status=visit_status)

        department = OrderedQueueView._resolve(
            Department, params.get('department'))
        if department is not None:
            queryset = queryset.filter(department=department)
        service_lane = OrderedQueueView._resolve(
            ServiceLane, params.get('service_lane'))
        if service_lane is not None:
            queryset = queryset.filter(service_lane=service_lane)

        patient_id = params.get('patient')
        if patient_id:
            queryset = queryset.filter(patient_id=patient_id)

        return queryset

    def post(self, request):
        serializer = VisitCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            visit = VisitService.create_visit(
                created_by=request.user, **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(getattr(exc, 'message_dict', exc.messages))
        return Response(
            VisitDetailSerializer(visit).data, status=status.HTTP_201_CREATED,
        )


class VisitDetailView(generics.RetrieveAPIView):
    """Aggregate visit detail: intake fields plus all workflow state."""

    permission_classes = [IsAuthenticated, IsClinicStaff]
    serializer_class = VisitDetailSerializer
    queryset = PatientVisit.objects.select_related(
        'patient', 'service_lane', 'department', 'assigned_provider',
    ).prefetch_related('staff_overrides__staff')


class MarkVisitWaitingView(APIView):
    """Move a visit into WAITING and create its queue entry."""

    permission_classes = [IsAuthenticated, CanMarkVisitWaiting]

    def post(self, request, visit_id):
        visit = get_object_or_404(PatientVisit, pk=visit_id)
        request_serializer = MarkWaitingRequestSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        params = request_serializer.validated_data

        try:
            visit, entry = VisitService.mark_visit_waiting(
                visit=visit,
                department=params.get('department'),
                service_lane=params.get('service_lane'),
                assigned_provider=params.get('assigned_provider'),
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(getattr(exc, 'message_dict', exc.messages))

        return Response({
            'visit': VisitDetailSerializer(visit).data,
            'queue_entry': QueueEntrySummarySerializer(entry).data,
        })


class DiagnosticStepListView(generics.ListAPIView):
    """List flow-plan steps across visits for the flow board."""

    permission_classes = [IsAuthenticated, IsClinicStaff]
    serializer_class = DiagnosticStepSerializer

    def get_queryset(self):
        queryset = DiagnosticStep.objects.select_related(
            'flow_plan__visit', 'department',
        ).order_by('flow_plan', 'sequence')

        params = self.request.query_params
        step_status = params.get('status')
        if step_status:
            valid_statuses = {value for value, _ in DiagnosticStep.Status.choices}
            if step_status not in valid_statuses:
                raise DRFValidationError(
                    {'status': f"Invalid status '{step_status}'."}
                )
            queryset = queryset.filter(status=step_status)

        step_type = params.get('step_type')
        if step_type:
            valid_types = {value for value, _ in DiagnosticStep.StepType.choices}
            if step_type not in valid_types:
                raise DRFValidationError(
                    {'step_type': f"Invalid step_type '{step_type}'."}
                )
            queryset = queryset.filter(step_type=step_type)

        department = OrderedQueueView._resolve(
            Department, params.get('department'))
        if department is not None:
            queryset = queryset.filter(department=department)

        return queryset
