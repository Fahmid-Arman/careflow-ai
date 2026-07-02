"""Service layer for patient visits and queue entries.

Visit creation, code generation, queue-entry creation, and status transitions
live here so the business logic stays in one testable place and model
``save()`` remains simple. Priority scoring is intentionally not implemented in
this phase; priority scores stay at their default of 0 unless supplied.
"""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from audit.utils import log_action
from catalog.models import ServiceLane

from .models import ClassificationResult, PatientVisit, QueueEntry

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
