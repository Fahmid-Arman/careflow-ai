"""Service layer for patient visits and queue entries.

Visit creation, code generation, queue-entry creation, and status transitions
live here so the business logic stays in one testable place and model
``save()`` remains simple. Priority scoring is intentionally not implemented in
this phase; priority scores stay at their default of 0 unless supplied.
"""
import math
from collections import Counter
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from audit.utils import log_action
from catalog.models import ServiceLane

from .models import (
    ClassificationResult, DiagnosticStep, PatientVisit, QueueEntry,
    VisitFlowPlan, WaitTimeEstimate,
)

VISIT_CODE_PREFIX = 'CFV'
VISIT_CODE_PADDING = 6


class VisitService:
    """Create visits and queue entries and perform basic status transitions."""

    @staticmethod
    def generate_visit_code():
        """Return the next sequential visit code, e.g. ``CFV-000001``.

        Deterministic and sequential: reads the highest existing code and
        increments it, falling back to a count-based number if a stored code is
        not in the expected format. Returns ``CFV-000001`` for an empty table.
        """
        prefix = f'{VISIT_CODE_PREFIX}-'
        last_code = (
            PatientVisit.objects
            .filter(visit_code__startswith=prefix)
            .order_by('-visit_code')
            .values_list('visit_code', flat=True)
            .first()
        )
        if last_code is None:
            next_number = 1
        else:
            suffix = last_code[len(prefix):]
            try:
                next_number = int(suffix) + 1
            except ValueError:
                next_number = PatientVisit.objects.count() + 1
        return f'{VISIT_CODE_PREFIX}-{next_number:0{VISIT_CODE_PADDING}d}'

    @classmethod
    def create_visit(cls, *, patient, visit_type, chief_complaint_text,
                     urgency_hint=PatientVisit.UrgencyHint.UNKNOWN,
                     risk_flag=False, service_lane=None, department=None,
                     assigned_provider=None, created_by=None,
                     arrival_time=None, visit_code=None):
        """Create and return a validated ``PatientVisit``.

        Resolves ``department`` from the service lane's default department, then
        from the assigned provider's department, when it is not supplied. A
        provider/department mismatch fails validation. Runs full validation
        before saving.
        """
        if department is None and service_lane is not None:
            department = service_lane.default_department
        if department is None and assigned_provider is not None:
            department = assigned_provider.department

        visit = PatientVisit(
            visit_code=visit_code or cls.generate_visit_code(),
            patient=patient,
            visit_type=visit_type,
            chief_complaint_text=chief_complaint_text,
            urgency_hint=urgency_hint,
            risk_flag=risk_flag,
            service_lane=service_lane,
            department=department,
            assigned_provider=assigned_provider,
            created_by=created_by,
        )
        if arrival_time is not None:
            visit.arrival_time = arrival_time
        visit.full_clean()
        visit.save()
        return visit

    @classmethod
    def create_queue_entry_for_visit(cls, *, visit, department=None,
                                     service_lane=None, assigned_provider=None,
                                     priority_score=None):
        """Create and return a validated ``QueueEntry`` for a visit.

        Falls back to the visit's department, service lane, assigned provider,
        and priority score when those are not supplied. A department must be
        resolvable, and the visit must not already have an active queue entry in
        that department.
        """
        if department is None:
            department = visit.department
        if service_lane is None:
            service_lane = visit.service_lane
        if assigned_provider is None:
            assigned_provider = visit.assigned_provider
        if priority_score is None:
            priority_score = visit.priority_score

        if department is None:
            raise ValidationError('A department is required to create a queue entry.')

        active_exists = QueueEntry.objects.filter(
            visit=visit,
            department=department,
            state__in=QueueEntry.ACTIVE_STATES,
        ).exists()
        if active_exists:
            raise ValidationError(
                'This visit already has an active queue entry in this department.'
            )

        entry = QueueEntry(
            visit=visit,
            department=department,
            service_lane=service_lane,
            assigned_provider=assigned_provider,
            priority_score=priority_score,
        )
        entry.full_clean()
        entry.save()
        return entry

    @classmethod
    def mark_visit_waiting(cls, *, visit, department=None, service_lane=None,
                           assigned_provider=None):
        """Move a visit to WAITING and create its queue entry atomically.

        Returns a ``(visit, queue_entry)`` tuple. The started/completed/
        cancelled timestamps are left unset. If the queue entry cannot be
        created, the status change is rolled back.
        """
        with transaction.atomic():
            visit.status = PatientVisit.Status.WAITING
            visit.full_clean()
            visit.save()
            entry = cls.create_queue_entry_for_visit(
                visit=visit,
                department=department,
                service_lane=service_lane,
                assigned_provider=assigned_provider,
            )
        return visit, entry


class ClassificationService:
    """Deterministic rule-based service-lane classification.

    Classifies a patient visit into an operational service lane using ordered
    keyword rules over the intake text plus structured signals (urgency hint,
    risk flag). This suggests an operational route only — it does not diagnose,
    predict disease, or recommend treatment — and staff review the result.
    """

    MODEL_VERSION = 'rules-v1'

    Urgency = PatientVisit.UrgencyHint

    # Ordered rules: the first rule whose keywords appear in the normalized
    # intake text wins. Emergency terms are checked before everything else.
    RULES = [
        {
            'name': 'emergency_attention_terms',
            'lane_code': ServiceLane.Code.EMERGENCY_ATTENTION,
            'urgency': Urgency.HIGH,
            'confidence': Decimal('0.92'),
            'keywords': (
                'chest pain', 'shortness of breath', 'breathing difficulty',
                'unconscious', 'severe bleeding', 'stroke', 'emergency',
                'severe pain', 'fainted',
            ),
            'reason': (
                'Operational red-flag terms detected in intake text; '
                'immediate staff review required.'
            ),
        },
        {
            'name': 'diagnostic_test_terms',
            'lane_code': ServiceLane.Code.DIAGNOSTIC_TEST,
            'urgency': Urgency.MEDIUM,
            'confidence': Decimal('0.82'),
            'keywords': (
                'blood test', 'cbc', 'xray', 'x-ray', 'scan', 'ultrasound',
                'ecg', 'lab test', 'sample collection', 'diagnostic',
            ),
            'reason': 'Diagnostic test terms detected in intake text.',
        },
        {
            'name': 'report_review_terms',
            'lane_code': ServiceLane.Code.REPORT_REVIEW,
            'urgency': Urgency.LOW,
            'confidence': Decimal('0.78'),
            'keywords': (
                'report', 'result', 'test result', 'review report',
                'show report', 'collect report',
            ),
            'reason': 'Report or result terms detected in intake text.',
        },
        {
            'name': 'medication_refill_terms',
            'lane_code': ServiceLane.Code.MEDICATION_REFILL,
            'urgency': Urgency.LOW,
            'confidence': Decimal('0.75'),
            'keywords': (
                'refill', 'medicine refill', 'medication', 'prescription',
                'repeat medicine', 'insulin refill',
            ),
            'reason': 'Medication refill terms detected in intake text.',
        },
        {
            'name': 'admin_billing_terms',
            'lane_code': ServiceLane.Code.ADMIN_BILLING_HELP,
            'urgency': Urgency.LOW,
            'confidence': Decimal('0.85'),
            'keywords': (
                'bill', 'payment', 'receipt', 'refund', 'insurance',
                'registration problem', 'billing',
            ),
            'reason': 'Administrative or billing terms detected in intake text.',
        },
        {
            'name': 'follow_up_terms',
            'lane_code': ServiceLane.Code.FOLLOW_UP_VISIT,
            'urgency': Urgency.MEDIUM,
            'confidence': Decimal('0.75'),
            'keywords': (
                'follow up', 'follow-up', 'followup', 'checkup',
                'doctor asked me to come again', 'revisit', 'previous visit',
            ),
            'reason': 'Follow-up visit terms detected in intake text.',
        },
    ]

    FALLBACK_RULE = {
        'name': 'general_consultation_fallback',
        'lane_code': ServiceLane.Code.GENERAL_CONSULTATION,
        'urgency': Urgency.LOW,
        'confidence': Decimal('0.50'),
        'keywords': (),
        'reason': (
            'No specific operational rule matched; routed to general '
            'consultation for staff review.'
        ),
    }

    # Confidence used when the structured CRITICAL urgency hint overrides a
    # non-emergency text match.
    CRITICAL_HINT_CONFIDENCE = Decimal('0.90')

    # One-step urgency boost ladder used for risk-flagged visits. Never boosts
    # to CRITICAL on its own.
    URGENCY_BOOST = {
        Urgency.UNKNOWN: Urgency.LOW,
        Urgency.LOW: Urgency.MEDIUM,
        Urgency.MEDIUM: Urgency.HIGH,
        Urgency.HIGH: Urgency.HIGH,
        Urgency.CRITICAL: Urgency.CRITICAL,
    }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def normalize_text(text):
        """Lowercase the intake text and collapse internal whitespace."""
        return ' '.join((text or '').lower().split())

    @staticmethod
    def get_service_lane_by_code(code):
        """Return the ServiceLane for ``code`` or raise a clear error."""
        try:
            return ServiceLane.objects.get(code=code)
        except ServiceLane.DoesNotExist:
            raise ValidationError(
                f"ServiceLane '{code}' is not configured. Seed the catalog "
                'service lanes before running classification.'
            )

    @classmethod
    def match_rules(cls, visit):
        """Apply the ordered rules and structured signals to a visit.

        Returns a dict with ``lane_code``, ``urgency``, ``confidence``, and
        ``explanation``. Deterministic: same visit fields always produce the
        same output.
        """
        text = cls.normalize_text(visit.chief_complaint_text)

        rule = None
        matched_terms = []
        for candidate in cls.RULES:
            terms = [kw for kw in candidate['keywords'] if kw in text]
            if terms:
                rule = candidate
                matched_terms = terms
                break
        if rule is None:
            rule = cls.FALLBACK_RULE

        lane_code = rule['lane_code']
        urgency = rule['urgency']
        confidence = rule['confidence']
        reason = rule['reason']
        adjustments = []

        # A structured CRITICAL urgency hint prefers emergency attention unless
        # the text clearly indicates an admin/billing-only case.
        if (visit.urgency_hint == cls.Urgency.CRITICAL
                and lane_code not in (ServiceLane.Code.EMERGENCY_ATTENTION,
                                      ServiceLane.Code.ADMIN_BILLING_HELP)):
            lane_code = ServiceLane.Code.EMERGENCY_ATTENTION
            urgency = cls.Urgency.CRITICAL
            confidence = cls.CRITICAL_HINT_CONFIDENCE
            adjustments.append(
                'CRITICAL urgency hint preferred emergency attention over '
                f"rule '{rule['name']}'."
            )

        if lane_code == ServiceLane.Code.EMERGENCY_ATTENTION:
            # Emergency lane: escalate to CRITICAL only when the structured
            # hint supports it.
            if visit.urgency_hint == cls.Urgency.CRITICAL:
                urgency = cls.Urgency.CRITICAL
        elif visit.risk_flag:
            # Risk-flagged visits get a single safe urgency boost; never to
            # CRITICAL from the flag alone.
            boosted = cls.URGENCY_BOOST[urgency]
            if boosted != urgency:
                adjustments.append(
                    f'risk_flag boosted urgency {urgency} -> {boosted}.'
                )
                urgency = boosted

        explanation = {
            'rule': rule['name'],
            'matched_terms': matched_terms,
            'reason': reason,
            'signals': {
                'urgency_hint': visit.urgency_hint,
                'risk_flag': visit.risk_flag,
                'visit_type': visit.visit_type,
            },
            'adjustments': adjustments,
            'note': (
                'Operational service-lane suggestion only; staff review '
                'required.'
            ),
        }

        return {
            'lane_code': lane_code,
            'urgency': urgency,
            'confidence': confidence,
            'explanation': explanation,
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @classmethod
    def classify_visit(cls, visit, *, created_by=None, apply_to_visit=True):
        """Classify a visit into an operational service lane.

        Creates a ``ClassificationResult`` (marking previous results for the
        visit as no longer current) and, when ``apply_to_visit`` is true,
        applies the suggested lane, urgency, and default department to the
        visit. Never modifies the priority score or creates queue entries.
        """
        outcome = cls.match_rules(visit)
        lane = cls.get_service_lane_by_code(outcome['lane_code'])

        with transaction.atomic():
            ClassificationResult.objects.filter(
                visit=visit, is_current=True,
            ).update(is_current=False)

            result = ClassificationResult(
                visit=visit,
                predicted_lane=lane,
                predicted_urgency=outcome['urgency'],
                confidence=outcome['confidence'],
                method=ClassificationResult.Method.RULE_BASED,
                explanation=outcome['explanation'],
                model_version=cls.MODEL_VERSION,
                is_current=True,
                created_by=created_by,
            )
            result.full_clean()
            result.save()

            if apply_to_visit:
                visit.service_lane = lane
                visit.urgency_hint = outcome['urgency']
                if visit.department_id is None and lane.default_department_id:
                    visit.department = lane.default_department
                visit.full_clean()
                visit.save()

            log_action(
                actor=created_by,
                action='VISIT_CLASSIFICATION_GENERATED',
                target=result,
                description=(
                    f'Visit {visit.visit_code} classified into {lane.code} '
                    f'({result.method}, confidence {result.confidence}).'
                ),
                metadata={
                    'visit_code': visit.visit_code,
                    'lane_code': lane.code,
                    'confidence': float(result.confidence),
                    'model_version': result.model_version,
                    'applied_to_visit': apply_to_visit,
                },
            )

        return result


class PriorityQueueService:
    """Deterministic queue priority scoring and ordering.

    Scores are plain integers: they are relative ranking weights stored in
    ``PositiveIntegerField`` columns, integer arithmetic is identical on every
    platform, and integers serialize cleanly to JSON. The waiting-time factor
    of 0.5 points per minute is implemented as floor division by two.
    """

    DEFAULT_LANE_PRIORITY = 30
    RISK_COMPONENT = 25
    APPOINTMENT_COMPONENT = 10
    LOAD_PENALTY_PER_ENTRY = 2

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _minutes_waited(visit, now):
        delta_seconds = (now - visit.arrival_time).total_seconds()
        return max(0, int(delta_seconds // 60))

    @classmethod
    def _department_load(cls, visit, department):
        """Count other visits' active queue entries in the department."""
        if department is None:
            return 0
        return (
            QueueEntry.objects
            .filter(department=department, state__in=QueueEntry.ACTIVE_STATES)
            .exclude(visit=visit)
            .count()
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @classmethod
    def calculate_priority_score(cls, visit, department=None, now=None,
                                 department_load=None):
        """Return ``{'score', 'tier', 'breakdown'}`` for a visit.

        Tier 0 is reserved for emergency-lane visits and CRITICAL urgency;
        everything else is tier 1. The score never goes below zero. Passing
        ``now`` makes the waiting-time component deterministic in tests, and
        ``department_load`` lets callers supply a precomputed load count.
        """
        now = now or timezone.now()
        department = department or visit.department

        lane = visit.service_lane
        lane_priority = lane.base_priority if lane else cls.DEFAULT_LANE_PRIORITY
        minutes_waited = cls._minutes_waited(visit, now)
        waiting_component = minutes_waited // 2
        risk_component = cls.RISK_COMPONENT if visit.risk_flag else 0
        appointment_component = (
            cls.APPOINTMENT_COMPONENT
            if visit.visit_type == PatientVisit.VisitType.APPOINTMENT else 0
        )
        if department_load is None:
            department_load = cls._department_load(visit, department)
        load_penalty = department_load * cls.LOAD_PENALTY_PER_ENTRY

        raw_score = (lane_priority + waiting_component + risk_component
                     + appointment_component - load_penalty)
        score = max(0, raw_score)

        is_emergency_lane = bool(
            lane and lane.code == ServiceLane.Code.EMERGENCY_ATTENTION
        )
        tier = 0 if (is_emergency_lane
                     or visit.urgency_hint == PatientVisit.UrgencyHint.CRITICAL) else 1

        breakdown = {
            'lane_code': lane.code if lane else None,
            'lane_priority': lane_priority,
            'minutes_waited': minutes_waited,
            'waiting_time_component': waiting_component,
            'risk_component': risk_component,
            'appointment_component': appointment_component,
            'department_load': department_load,
            'department_load_penalty': load_penalty,
            'raw_score': raw_score,
        }
        return {'score': score, 'tier': tier, 'breakdown': breakdown}

    @classmethod
    def recalculate_visit_priority(cls, visit, department=None, now=None,
                                   actor=None):
        """Calculate the visit's priority and persist it.

        Updates ``visit.priority_score`` and the priority score of the visit's
        active queue entries (scoped to ``department`` when one is resolvable).
        Returns ``{'visit', 'score', 'tier', 'breakdown'}``.
        """
        department = department or visit.department
        result = cls.calculate_priority_score(visit, department=department, now=now)

        with transaction.atomic():
            visit.priority_score = result['score']
            visit.full_clean()
            visit.save()

            entries = QueueEntry.objects.filter(
                visit=visit, state__in=QueueEntry.ACTIVE_STATES,
            )
            if department is not None:
                entries = entries.filter(department=department)
            for entry in entries:
                entry.priority_score = result['score']
                entry.full_clean()
                entry.save()

            log_action(
                actor=actor,
                action='VISIT_PRIORITY_RECALCULATED',
                target=visit,
                description=(
                    f'Priority recalculated for visit {visit.visit_code}: '
                    f"score {result['score']} (tier {result['tier']})."
                ),
                metadata={
                    'visit_code': visit.visit_code,
                    'score': result['score'],
                    'tier': result['tier'],
                    'breakdown': result['breakdown'],
                },
            )

        return {
            'visit': visit,
            'score': result['score'],
            'tier': result['tier'],
            'breakdown': result['breakdown'],
        }

    @classmethod
    def get_ordered_queue(cls, department=None, service_lane=None,
                          include_states=None, now=None):
        """Return queue entries in deterministic service order.

        Scores are computed in memory and never saved here: listing a queue is
        a read operation, and waiting-time components change continuously, so
        persisting on read would mutate data as a side effect. Persisted scores
        are updated explicitly via ``recalculate_visit_priority``.

        Ordering: tier ascending, score descending, enqueued_at ascending,
        visit_code ascending as the final tie-breaker.
        """
        now = now or timezone.now()
        states = list(include_states) if include_states else list(QueueEntry.ACTIVE_STATES)

        entries = (
            QueueEntry.objects
            .filter(state__in=states)
            .select_related('visit', 'visit__patient', 'visit__service_lane',
                            'department', 'service_lane')
        )
        if department is not None:
            entries = entries.filter(department=department)
        if service_lane is not None:
            entries = entries.filter(service_lane=service_lane)

        # Precompute active load per department with one query so each visit's
        # own active entry is excluded from its penalty.
        load_by_department = Counter(
            QueueEntry.objects
            .filter(state__in=QueueEntry.ACTIVE_STATES)
            .values_list('department_id', flat=True)
        )

        items = []
        for entry in entries:
            own_active = 1 if entry.state in QueueEntry.ACTIVE_STATES else 0
            department_load = max(
                0, load_by_department.get(entry.department_id, 0) - own_active,
            )
            result = cls.calculate_priority_score(
                entry.visit,
                department=entry.department,
                now=now,
                department_load=department_load,
            )
            sort_key = (result['tier'], -result['score'], entry.enqueued_at,
                        entry.visit.visit_code)
            items.append({
                'queue_entry': entry,
                'visit': entry.visit,
                'score': result['score'],
                'tier': result['tier'],
                'breakdown': result['breakdown'],
                'sort_key': sort_key,
            })

        items.sort(key=lambda item: item['sort_key'])
        return items


class WaitTimeService:
    """Deterministic waiting-time estimation for patient visits.

    Estimates use simple operational assumptions: the wait is the total
    service minutes of everyone ahead in the department queue divided by the
    department's parallel capacity, rounded up.
    """

    METHOD = WaitTimeEstimate.Method.DETERMINISTIC_V1

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def get_service_minutes_for_visit(visit, department, queue_entry=None):
        """Return ``(minutes, source)`` for the visit's expected service time.

        Resolution order: queue entry provider, visit provider, service lane
        baseline, then department baseline.
        """
        if queue_entry is not None and queue_entry.assigned_provider_id:
            return (
                queue_entry.assigned_provider.average_consultation_minutes,
                'queue_entry.assigned_provider.average_consultation_minutes',
            )
        if visit.assigned_provider_id:
            return (
                visit.assigned_provider.average_consultation_minutes,
                'visit.assigned_provider.average_consultation_minutes',
            )
        if visit.service_lane_id:
            return (
                visit.service_lane.base_service_minutes,
                'visit.service_lane.base_service_minutes',
            )
        return (
            department.base_service_minutes,
            'department.base_service_minutes',
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @classmethod
    def estimate_wait_time(cls, visit, department=None, queue_entry=None,
                           created_by=None, persist=True, now=None):
        """Estimate queue wait, service, and total minutes for a visit.

        Returns a saved ``WaitTimeEstimate`` when ``persist`` is true, or a
        dict of the calculated fields when it is false. Raises
        ``ValidationError`` when no department can be resolved or the queue
        entry does not match the visit/department.
        """
        now = now or timezone.now()

        if queue_entry is not None:
            if queue_entry.visit_id != visit.pk:
                raise ValidationError(
                    'Queue entry does not belong to this visit.'
                )
            if department is not None and queue_entry.department_id != department.pk:
                raise ValidationError(
                    'Queue entry department does not match the requested department.'
                )

        department = (
            department
            or (queue_entry.department if queue_entry else None)
            or visit.department
        )
        if department is None:
            raise ValidationError(
                'A department is required to estimate waiting time.'
            )

        ordered = PriorityQueueService.get_ordered_queue(
            department=department, now=now,
        )

        # Entries ahead: everything before this visit's active entry, or —
        # when the visit is not queued yet — everything that would sort before
        # its hypothetical position (own score, enqueued now).
        position_basis = 'active_queue_entry'
        ahead = None
        for index, item in enumerate(ordered):
            if item['visit'].pk == visit.pk:
                ahead = ordered[:index]
                break
        if ahead is None:
            position_basis = 'hypothetical_position'
            own = PriorityQueueService.calculate_priority_score(
                visit, department=department, now=now,
            )
            own_key = (own['tier'], -own['score'], now, visit.visit_code)
            ahead = [item for item in ordered if item['sort_key'] < own_key]

        sum_service_minutes_ahead = 0
        for item in ahead:
            minutes, _ = cls.get_service_minutes_for_visit(
                item['visit'], department, queue_entry=item['queue_entry'],
            )
            sum_service_minutes_ahead += minutes

        capacity = max(1, department.parallel_capacity)
        queue_wait_minutes = (
            math.ceil(sum_service_minutes_ahead / capacity)
            if sum_service_minutes_ahead else 0
        )
        service_minutes, service_minutes_source = cls.get_service_minutes_for_visit(
            visit, department, queue_entry=queue_entry,
        )
        total_minutes = queue_wait_minutes + service_minutes

        inputs = {
            'patients_ahead': len(ahead),
            'sum_service_minutes_ahead': sum_service_minutes_ahead,
            'parallel_capacity': capacity,
            'service_minutes': service_minutes,
            'service_minutes_source': service_minutes_source,
            'position_basis': position_basis,
            'department_code': department.code,
            'active_states_considered': [str(s) for s in QueueEntry.ACTIVE_STATES],
            'calculated_at': now.isoformat(),
            'calculation': (
                'queue_wait = ceil(sum_service_minutes_ahead / parallel_capacity); '
                'total = queue_wait + service_minutes'
            ),
        }

        if not persist:
            return {
                'visit': visit,
                'department': department,
                'queue_entry': queue_entry,
                'queue_wait_minutes': queue_wait_minutes,
                'service_minutes': service_minutes,
                'total_minutes': total_minutes,
                'method': str(cls.METHOD),
                'inputs': inputs,
            }

        with transaction.atomic():
            estimate = WaitTimeEstimate(
                visit=visit,
                department=department,
                queue_entry=queue_entry,
                queue_wait_minutes=queue_wait_minutes,
                service_minutes=service_minutes,
                total_minutes=total_minutes,
                method=cls.METHOD,
                inputs=inputs,
                created_by=created_by,
            )
            estimate.full_clean()
            estimate.save()

            log_action(
                actor=created_by,
                action='WAIT_ESTIMATE_GENERATED',
                target=estimate,
                description=(
                    f'Wait-time estimate generated for visit {visit.visit_code}: '
                    f'{queue_wait_minutes} min wait + {service_minutes} min '
                    f'service = {total_minutes} min total.'
                ),
                metadata={
                    'visit_code': visit.visit_code,
                    'department_code': department.code,
                    'queue_wait_minutes': queue_wait_minutes,
                    'service_minutes': service_minutes,
                    'total_minutes': total_minutes,
                },
            )

        return estimate


class DiagnosticFlowService:
    """Rule-based OPD and diagnostic flow planning.

    Generates an ordered list of operational clinic steps for a visit based on
    its service lane, and manages step status transitions. The plans describe
    clinic workflow stations only — never diagnosis, treatment, or medical
    advice.
    """

    METHOD = VisitFlowPlan.Method.RULE_BASED_V1

    StepType = DiagnosticStep.StepType
    StepStatus = DiagnosticStep.Status

    # Ordered step templates per service lane: (step_type, label, minutes).
    FLOW_TEMPLATES = {
        ServiceLane.Code.EMERGENCY_ATTENTION: (
            (StepType.URGENT_REVIEW, 'Urgent Review Desk', 5),
            (StepType.EMERGENCY_DESK, 'Emergency Desk', 15),
        ),
        ServiceLane.Code.GENERAL_CONSULTATION: (
            (StepType.REGISTRATION, 'Registration', 5),
            (StepType.DOCTOR_CONSULTATION, 'Doctor Consultation', 12),
        ),
        ServiceLane.Code.FOLLOW_UP_VISIT: (
            (StepType.REGISTRATION, 'Registration', 5),
            (StepType.DOCTOR_CONSULTATION, 'Follow-up Consultation', 10),
        ),
        ServiceLane.Code.DIAGNOSTIC_TEST: (
            (StepType.REGISTRATION, 'Registration', 5),
            (StepType.PAYMENT, 'Payment Counter', 5),
            (StepType.SAMPLE_COLLECTION, 'Sample Collection', 10),
            (StepType.REPORT_COLLECTION, 'Report Collection', 20),
            (StepType.DOCTOR_REVIEW, 'Doctor Review', 10),
        ),
        ServiceLane.Code.REPORT_REVIEW: (
            (StepType.REGISTRATION, 'Registration', 5),
            (StepType.REPORT_COLLECTION, 'Report Review Desk', 8),
            (StepType.DOCTOR_REVIEW, 'Doctor Review', 10),
        ),
        ServiceLane.Code.MEDICATION_REFILL: (
            (StepType.REGISTRATION, 'Registration', 5),
            (StepType.PHARMACY, 'Medication Refill Desk', 8),
        ),
        ServiceLane.Code.ADMIN_BILLING_HELP: (
            (StepType.REGISTRATION, 'Registration', 5),
            (StepType.ADMIN_BILLING, 'Admin/Billing Desk', 10),
        ),
    }

    # Step types that take place in the visit's routed department; other
    # steps (registration, payment) are shared desks and stay unassigned in
    # this version. No departments are created implicitly.
    DEPARTMENT_BOUND_STEP_TYPES = (
        StepType.DOCTOR_CONSULTATION,
        StepType.DOCTOR_REVIEW,
        StepType.EMERGENCY_DESK,
    )

    # Steps that indicate the visit is in a diagnostic stage rather than a
    # consultation stage.
    DIAGNOSTIC_STEP_TYPES = (
        StepType.SAMPLE_COLLECTION,
        StepType.IMAGING,
        StepType.REPORT_COLLECTION,
    )

    # Allowed step status transitions; terminal states allow none.
    ALLOWED_TRANSITIONS = {
        StepStatus.PENDING: (StepStatus.IN_PROGRESS, StepStatus.SKIPPED,
                             StepStatus.CANCELLED),
        StepStatus.IN_PROGRESS: (StepStatus.DONE, StepStatus.CANCELLED),
        StepStatus.DONE: (),
        StepStatus.SKIPPED: (),
        StepStatus.CANCELLED: (),
    }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @classmethod
    def generate_flow_plan(cls, visit, *, generated_by=None,
                           replace_existing=True):
        """Generate and return the rule-based flow plan for a visit.

        Requires the visit to have a service lane. Replaces any existing plan
        (and its steps) when ``replace_existing`` is true; otherwise an
        existing plan raises ``ValidationError``. All writes happen inside one
        transaction, so a failed generation leaves the previous plan intact.
        """
        lane = visit.service_lane
        if lane is None:
            raise ValidationError(
                'Visit has no service lane; classify the visit before '
                'generating a flow plan.'
            )
        template = cls.FLOW_TEMPLATES.get(lane.code)
        if template is None:
            raise ValidationError(
                f"No flow template is defined for service lane '{lane.code}'."
            )

        with transaction.atomic():
            existing = VisitFlowPlan.objects.filter(visit=visit).first()
            if existing is not None:
                if not replace_existing:
                    raise ValidationError(
                        'A flow plan already exists for this visit.'
                    )
                existing.delete()  # cascades to its steps

            total_minutes = sum(minutes for _, _, minutes in template)
            plan = VisitFlowPlan(
                visit=visit,
                method=cls.METHOD,
                total_expected_minutes=total_minutes,
                generated_by=generated_by,
            )
            plan.full_clean()
            plan.save()

            for sequence, (step_type, label, minutes) in enumerate(template, start=1):
                department = None
                if (visit.department_id
                        and step_type in cls.DEPARTMENT_BOUND_STEP_TYPES):
                    department = visit.department
                step = DiagnosticStep(
                    flow_plan=plan,
                    sequence=sequence,
                    step_type=step_type,
                    label=label,
                    department=department,
                    expected_minutes=minutes,
                )
                step.full_clean()
                step.save()

            log_action(
                actor=generated_by,
                action='VISIT_FLOW_GENERATED',
                target=plan,
                description=(
                    f'Flow plan generated for visit {visit.visit_code} '
                    f'({lane.code}): {len(template)} steps, '
                    f'{total_minutes} expected minutes.'
                ),
                metadata={
                    'visit_code': visit.visit_code,
                    'lane_code': lane.code,
                    'step_count': len(template),
                    'total_expected_minutes': total_minutes,
                    'replaced_existing': existing is not None,
                },
            )

        return plan

    @classmethod
    def advance_step(cls, step, new_status, *, actor=None, now=None):
        """Move a step to ``new_status`` and sync the visit status.

        Valid transitions: PENDING to IN_PROGRESS/SKIPPED/CANCELLED and
        IN_PROGRESS to DONE/CANCELLED. DONE, SKIPPED, and CANCELLED are
        terminal. Timestamps are set on first entry into the matching status.
        """
        now = now or timezone.now()

        valid_statuses = {value for value, _ in DiagnosticStep.Status.choices}
        if new_status not in valid_statuses:
            raise ValidationError(f"Unknown step status '{new_status}'.")

        from_status = step.status
        if new_status not in cls.ALLOWED_TRANSITIONS.get(from_status, ()):
            raise ValidationError(
                f"Invalid step transition {from_status} -> {new_status}."
            )

        with transaction.atomic():
            step.status = new_status
            if new_status == cls.StepStatus.IN_PROGRESS and step.started_at is None:
                step.started_at = now
            if new_status in DiagnosticStep.COMPLETED_STATUSES:
                if step.completed_at is None:
                    step.completed_at = now
                if new_status == cls.StepStatus.DONE and step.started_at is None:
                    step.started_at = now
            step.full_clean()
            step.save()

            cls.sync_visit_status_from_steps(step.flow_plan, now=now)

            log_action(
                actor=actor,
                action='VISIT_FLOW_STEP_ADVANCED',
                target=step,
                description=(
                    f'Step {step.sequence} ({step.label}) of visit '
                    f'{step.flow_plan.visit.visit_code} moved '
                    f'{from_status} -> {new_status}.'
                ),
                metadata={
                    'visit_code': step.flow_plan.visit.visit_code,
                    'sequence': step.sequence,
                    'step_type': step.step_type,
                    'from_status': from_status,
                    'to_status': new_status,
                },
            )

        return step

    @classmethod
    def sync_visit_status_from_steps(cls, flow_plan, now=None):
        """Update the visit status from the plan's step progress.

        Deterministic rules: all steps DONE/SKIPPED completes the visit; all
        steps CANCELLED cancels it; a step IN_PROGRESS puts the visit in
        IN_DIAGNOSTIC (diagnostic step types) or IN_SERVICE. Mixed states with
        no step in progress are left unchanged.
        """
        now = now or timezone.now()
        steps = list(flow_plan.steps.all())
        if not steps:
            return flow_plan.visit

        visit = flow_plan.visit
        statuses = {step.status for step in steps}

        if statuses <= {cls.StepStatus.DONE, cls.StepStatus.SKIPPED}:
            visit.status = PatientVisit.Status.COMPLETED
            if visit.completed_at is None:
                visit.completed_at = now
        elif statuses == {cls.StepStatus.CANCELLED}:
            visit.status = PatientVisit.Status.CANCELLED
            if visit.cancelled_at is None:
                visit.cancelled_at = now
        else:
            in_progress = [step for step in steps
                           if step.status == cls.StepStatus.IN_PROGRESS]
            if not in_progress:
                # Mixed pending/terminal states with nothing active: no
                # unambiguous visit status, so leave it unchanged.
                return visit
            active = min(in_progress, key=lambda step: step.sequence)
            if active.step_type in cls.DIAGNOSTIC_STEP_TYPES:
                visit.status = PatientVisit.Status.IN_DIAGNOSTIC
            else:
                visit.status = PatientVisit.Status.IN_SERVICE
            if visit.started_at is None:
                visit.started_at = now

        visit.full_clean()
        visit.save()
        return visit
