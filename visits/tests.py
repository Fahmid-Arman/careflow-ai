from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APIClient

from audit.models import AuditLog
from catalog.models import Department, Provider, ServiceLane
from patients.models import Patient
from visits.models import (
    ClassificationResult, DiagnosticStep, PatientVisit, QueueEntry,
    StaffOverride, VisitFlowPlan, WaitTimeEstimate,
)
from visits.services import (
    ClassificationService, DiagnosticFlowService, OverrideService,
    PriorityQueueService, VisitService, WaitTimeService,
)

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def make_provider_user(username):
    return User.objects.create_user(username=username, password='pass123',
                                    role=User.Role.PROVIDER)


def make_department(code='GENERAL_MED', name='General Medicine', **kwargs):
    return Department.objects.create(code=code, name=name, **kwargs)


def make_service_lane(code=ServiceLane.Code.GENERAL_CONSULTATION,
                      name='General Consultation', base_priority=45,
                      base_service_minutes=10, **kwargs):
    return ServiceLane.objects.create(
        code=code, name=name, base_priority=base_priority,
        base_service_minutes=base_service_minutes, **kwargs,
    )


def make_provider(department, username='provider_user', **kwargs):
    return Provider.objects.create(user=make_provider_user(username),
                                   department=department, **kwargs)


def make_patient(patient_code='CFP-000001', full_name='Synthetic Patient',
                 age=30, **kwargs):
    return Patient.objects.create(patient_code=patient_code,
                                  full_name=full_name, age=age, **kwargs)


def make_visit(patient, visit_code='CFV-000001',
               chief_complaint_text='Routine checkup queue',
               visit_type=PatientVisit.VisitType.WALK_IN, **kwargs):
    return PatientVisit.objects.create(
        visit_code=visit_code, patient=patient, visit_type=visit_type,
        chief_complaint_text=chief_complaint_text, **kwargs,
    )


# ============================================================
# PatientVisit model
# ============================================================

class PatientVisitModelTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.dept = make_department()

    def test_can_create_valid_visit(self):
        visit = make_visit(self.patient, department=self.dept)
        self.assertEqual(visit.status, PatientVisit.Status.REGISTERED)
        self.assertEqual(visit.urgency_hint, PatientVisit.UrgencyHint.UNKNOWN)
        self.assertEqual(visit.priority_score, 0)

    def test_visit_code_uniqueness_is_enforced(self):
        make_visit(self.patient, visit_code='CFV-000001')
        with self.assertRaises(IntegrityError):
            make_visit(self.patient, visit_code='CFV-000001')

    def test_chief_complaint_text_cannot_be_blank(self):
        visit = PatientVisit(
            visit_code='CFV-000002', patient=self.patient,
            visit_type=PatientVisit.VisitType.WALK_IN, chief_complaint_text='   ',
        )
        with self.assertRaises(ValidationError):
            visit.full_clean()

    def test_priority_score_cannot_be_negative(self):
        visit = PatientVisit(
            visit_code='CFV-000003', patient=self.patient,
            visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', priority_score=-1,
        )
        with self.assertRaises(ValidationError):
            visit.full_clean()

    def test_assigned_provider_must_match_department(self):
        dept_a = make_department(code='DEPT_A', name='Alpha')
        dept_b = make_department(code='DEPT_B', name='Bravo')
        provider = make_provider(dept_a, username='pa')
        visit = PatientVisit(
            visit_code='CFV-000004', patient=self.patient,
            visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', department=dept_b,
            assigned_provider=provider,
        )
        with self.assertRaises(ValidationError):
            visit.full_clean()

    def test_completed_at_invalid_unless_status_completed(self):
        visit = PatientVisit(
            visit_code='CFV-000005', patient=self.patient,
            visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', status=PatientVisit.Status.WAITING,
            completed_at=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            visit.full_clean()

    def test_cancelled_at_invalid_unless_status_cancelled(self):
        visit = PatientVisit(
            visit_code='CFV-000006', patient=self.patient,
            visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', status=PatientVisit.Status.WAITING,
            cancelled_at=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            visit.full_clean()

    def test_started_at_invalid_when_status_registered(self):
        visit = PatientVisit(
            visit_code='CFV-000007', patient=self.patient,
            visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', status=PatientVisit.Status.REGISTERED,
            started_at=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            visit.full_clean()

    def test_started_at_allowed_when_status_in_service(self):
        visit = PatientVisit(
            visit_code='CFV-000008', patient=self.patient,
            visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', status=PatientVisit.Status.IN_SERVICE,
            started_at=timezone.now(),
        )
        visit.full_clean()  # should not raise

    def test_str_is_useful(self):
        visit = make_visit(self.patient, visit_code='CFV-000009')
        self.assertIn('CFV-000009', str(visit))
        self.assertIn(self.patient.patient_code, str(visit))

    def test_ordering_newest_arrival_first(self):
        now = timezone.now()
        older = make_visit(self.patient, visit_code='CFV-000001',
                           arrival_time=now - timedelta(hours=2))
        newer = make_visit(self.patient, visit_code='CFV-000002',
                           arrival_time=now)
        visits = list(PatientVisit.objects.all())
        self.assertEqual(visits[0], newer)
        self.assertEqual(visits[-1], older)


# ============================================================
# QueueEntry model
# ============================================================

class QueueEntryModelTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.dept = make_department()
        self.visit = make_visit(self.patient, department=self.dept)

    def test_can_create_valid_queue_entry(self):
        entry = QueueEntry.objects.create(visit=self.visit, department=self.dept)
        self.assertEqual(entry.state, QueueEntry.State.QUEUED)
        self.assertEqual(entry.priority_score, 0)

    def test_priority_score_cannot_be_negative(self):
        entry = QueueEntry(visit=self.visit, department=self.dept, priority_score=-1)
        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_assigned_provider_must_match_department(self):
        other_dept = make_department(code='OTHER', name='Other')
        provider = make_provider(other_dept, username='qp')
        entry = QueueEntry(visit=self.visit, department=self.dept,
                           assigned_provider=provider)
        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_duplicate_active_entry_rejected_by_validation(self):
        QueueEntry.objects.create(visit=self.visit, department=self.dept)
        duplicate = QueueEntry(visit=self.visit, department=self.dept)
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_duplicate_active_entry_rejected_by_db_constraint(self):
        QueueEntry.objects.create(visit=self.visit, department=self.dept)
        with self.assertRaises(IntegrityError):
            QueueEntry.objects.create(visit=self.visit, department=self.dept)

    def test_active_entry_allowed_when_previous_is_done(self):
        first = QueueEntry.objects.create(visit=self.visit, department=self.dept)
        first.state = QueueEntry.State.DONE
        first.completed_at = timezone.now()
        first.save()
        second = QueueEntry(visit=self.visit, department=self.dept)
        second.full_clean()  # should not raise
        second.save()
        self.assertEqual(
            QueueEntry.objects.filter(visit=self.visit, department=self.dept).count(),
            2,
        )

    def test_started_at_invalid_when_state_queued(self):
        entry = QueueEntry(visit=self.visit, department=self.dept,
                           state=QueueEntry.State.QUEUED, started_at=timezone.now())
        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_completed_at_invalid_when_state_queued(self):
        entry = QueueEntry(visit=self.visit, department=self.dept,
                           state=QueueEntry.State.QUEUED, completed_at=timezone.now())
        with self.assertRaises(ValidationError):
            entry.full_clean()

    def test_str_is_useful(self):
        entry = QueueEntry.objects.create(visit=self.visit, department=self.dept)
        text = str(entry)
        self.assertIn(self.visit.visit_code, text)
        self.assertIn(self.dept.code, text)
        self.assertIn(entry.state, text)


# ============================================================
# VisitService
# ============================================================

class VisitServiceTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.dept = make_department()

    def test_generate_visit_code_empty_table(self):
        self.assertEqual(VisitService.generate_visit_code(), 'CFV-000001')

    def test_generate_visit_code_with_existing(self):
        make_visit(self.patient, visit_code='CFV-000001')
        make_visit(self.patient, visit_code='CFV-000002')
        self.assertEqual(VisitService.generate_visit_code(), 'CFV-000003')

    def test_create_visit_generates_code_automatically(self):
        first = VisitService.create_visit(
            patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue',
        )
        second = VisitService.create_visit(
            patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue',
        )
        self.assertEqual(first.visit_code, 'CFV-000001')
        self.assertEqual(second.visit_code, 'CFV-000002')

    def test_create_visit_sets_department_from_service_lane_default(self):
        lane = make_service_lane(default_department=self.dept)
        visit = VisitService.create_visit(
            patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', service_lane=lane,
        )
        self.assertEqual(visit.department, self.dept)

    def test_create_visit_sets_department_from_provider(self):
        provider = make_provider(self.dept, username='pdept')
        visit = VisitService.create_visit(
            patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', assigned_provider=provider,
        )
        self.assertEqual(visit.department, self.dept)

    def test_create_visit_rejects_provider_department_mismatch(self):
        dept_b = make_department(code='DEPT_B', name='Bravo')
        provider = make_provider(self.dept, username='pmix')
        with self.assertRaises(ValidationError):
            VisitService.create_visit(
                patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
                chief_complaint_text='Queue', department=dept_b,
                assigned_provider=provider,
            )

    def test_create_visit_runs_validation_before_saving(self):
        with self.assertRaises(ValidationError):
            VisitService.create_visit(
                patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
                chief_complaint_text='   ',
            )
        self.assertEqual(PatientVisit.objects.count(), 0)

    def test_create_queue_entry_uses_visit_defaults(self):
        lane = make_service_lane(default_department=self.dept)
        visit = VisitService.create_visit(
            patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', service_lane=lane,
        )
        entry = VisitService.create_queue_entry_for_visit(visit=visit)
        self.assertEqual(entry.department, self.dept)
        self.assertEqual(entry.service_lane, lane)
        self.assertEqual(entry.priority_score, visit.priority_score)

    def test_create_queue_entry_rejects_missing_department(self):
        visit = VisitService.create_visit(
            patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue',
        )
        with self.assertRaises(ValidationError):
            VisitService.create_queue_entry_for_visit(visit=visit)

    def test_create_queue_entry_prevents_duplicate_active(self):
        visit = VisitService.create_visit(
            patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', department=self.dept,
        )
        VisitService.create_queue_entry_for_visit(visit=visit)
        with self.assertRaises(ValidationError):
            VisitService.create_queue_entry_for_visit(visit=visit)

    def test_mark_visit_waiting_sets_status_and_creates_entry(self):
        visit = VisitService.create_visit(
            patient=self.patient, visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Queue', department=self.dept,
        )
        updated, entry = VisitService.mark_visit_waiting(visit=visit)
        self.assertEqual(updated.status, PatientVisit.Status.WAITING)
        self.assertEqual(entry.visit, visit)
        self.assertEqual(entry.department, self.dept)
        self.assertIsNone(updated.started_at)
        self.assertIsNone(updated.completed_at)
        self.assertIsNone(updated.cancelled_at)


# ---------------------------------------------------------------------------
# Classification helpers
# ---------------------------------------------------------------------------
LANE_DEFS = {
    ServiceLane.Code.EMERGENCY_ATTENTION:  ('Emergency Attention', 100, 5),
    ServiceLane.Code.GENERAL_CONSULTATION: ('General Consultation', 45, 10),
    ServiceLane.Code.FOLLOW_UP_VISIT:      ('Follow-up Visit', 50, 10),
    ServiceLane.Code.DIAGNOSTIC_TEST:      ('Diagnostic Test', 55, 15),
    ServiceLane.Code.REPORT_REVIEW:        ('Report Review', 40, 10),
    ServiceLane.Code.MEDICATION_REFILL:    ('Medication Refill', 30, 5),
    ServiceLane.Code.ADMIN_BILLING_HELP:   ('Admin/Billing Help', 20, 5),
}


def make_all_lanes():
    """Create every catalog service lane; returns a dict keyed by code."""
    lanes = {}
    for code, (name, priority, minutes) in LANE_DEFS.items():
        lanes[code] = ServiceLane.objects.create(
            code=code, name=name, base_priority=priority,
            base_service_minutes=minutes,
        )
    return lanes


def make_intake_visit(patient, text, visit_code='CFV-000001',
                      visit_type=PatientVisit.VisitType.WALK_IN, **kwargs):
    """Create a visit with the given intake text for classification tests."""
    return PatientVisit.objects.create(
        visit_code=visit_code, patient=patient, visit_type=visit_type,
        chief_complaint_text=text, **kwargs,
    )


# ============================================================
# ClassificationResult model
# ============================================================

class ClassificationResultModelTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.visit = make_intake_visit(self.patient, 'General intake note')
        self.lane = make_service_lane()

    def make_result(self, **kwargs):
        defaults = {
            'visit': self.visit,
            'predicted_lane': self.lane,
            'predicted_urgency': PatientVisit.UrgencyHint.LOW,
            'confidence': Decimal('0.80'),
            'explanation': {'rule': 'test_rule', 'matched_terms': []},
        }
        defaults.update(kwargs)
        return ClassificationResult(**defaults)

    def test_can_create_valid_classification_result(self):
        result = self.make_result()
        result.full_clean()
        result.save()
        self.assertTrue(result.is_current)
        self.assertEqual(result.method, ClassificationResult.Method.RULE_BASED)
        self.assertEqual(result.model_version, 'rules-v1')

    def test_confidence_cannot_be_below_zero(self):
        result = self.make_result(confidence=Decimal('-0.1'))
        with self.assertRaises(ValidationError):
            result.full_clean()

    def test_confidence_cannot_be_above_one(self):
        result = self.make_result(confidence=Decimal('1.5'))
        with self.assertRaises(ValidationError):
            result.full_clean()

    def test_explanation_cannot_be_empty(self):
        result = self.make_result(explanation={})
        with self.assertRaises(ValidationError):
            result.full_clean()

    def test_only_one_current_classification_per_visit(self):
        first = self.make_result()
        first.full_clean()
        first.save()
        duplicate = self.make_result()
        with self.assertRaises(ValidationError):
            duplicate.full_clean()
        with self.assertRaises(IntegrityError):
            duplicate.save()

    def test_second_result_allowed_when_first_not_current(self):
        first = self.make_result(is_current=False)
        first.full_clean()
        first.save()
        second = self.make_result()
        second.full_clean()  # should not raise
        second.save()
        self.assertEqual(
            ClassificationResult.objects.filter(visit=self.visit).count(), 2,
        )

    def test_str_is_useful(self):
        result = self.make_result()
        result.save()
        text = str(result)
        self.assertIn(self.visit.visit_code, text)
        self.assertIn(self.lane.code, text)
        self.assertIn('0.8', text)


# ============================================================
# ClassificationService
# ============================================================

class ClassificationServiceTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.lanes = make_all_lanes()

    def classify_text(self, text, **visit_kwargs):
        visit = make_intake_visit(self.patient, text, **visit_kwargs)
        return visit, ClassificationService.classify_visit(visit)

    def test_emergency_keywords_classify_to_emergency(self):
        visit, result = self.classify_text('Sudden chest pain while walking')
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.EMERGENCY_ATTENTION)
        self.assertEqual(result.predicted_urgency, PatientVisit.UrgencyHint.HIGH)
        self.assertIn('chest pain', result.explanation['matched_terms'])

    def test_diagnostic_keywords_classify_to_diagnostic_test(self):
        visit, result = self.classify_text('Came for a blood test today')
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.DIAGNOSTIC_TEST)
        self.assertEqual(result.predicted_urgency, PatientVisit.UrgencyHint.MEDIUM)

    def test_report_keywords_classify_to_report_review(self):
        visit, result = self.classify_text('I want to collect my report')
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.REPORT_REVIEW)

    def test_medication_keywords_classify_to_medication_refill(self):
        visit, result = self.classify_text('Need an insulin refill please')
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.MEDICATION_REFILL)

    def test_billing_keywords_classify_to_admin_billing(self):
        visit, result = self.classify_text('Problem with my bill payment')
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.ADMIN_BILLING_HELP)

    def test_follow_up_keywords_classify_to_follow_up(self):
        visit, result = self.classify_text('Doctor asked for a follow up next week')
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.FOLLOW_UP_VISIT)

    def test_fallback_classifies_to_general_consultation(self):
        visit, result = self.classify_text('Mild headache for two days')
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.GENERAL_CONSULTATION)
        self.assertEqual(result.explanation['rule'], 'general_consultation_fallback')
        self.assertEqual(float(result.confidence), 0.50)

    def test_risk_flag_boosts_urgency_safely(self):
        visit, result = self.classify_text('Need an insulin refill please',
                                           risk_flag=True)
        # MEDICATION_REFILL base urgency LOW is boosted one step to MEDIUM.
        self.assertEqual(result.predicted_urgency, PatientVisit.UrgencyHint.MEDIUM)
        self.assertTrue(result.explanation['adjustments'])

    def test_risk_flag_never_boosts_to_critical(self):
        visit, result = self.classify_text('Doctor asked for a follow up',
                                           risk_flag=True)
        # FOLLOW_UP_VISIT base urgency MEDIUM boosts to HIGH, never CRITICAL.
        self.assertEqual(result.predicted_urgency, PatientVisit.UrgencyHint.HIGH)

    def test_critical_hint_prefers_emergency_attention(self):
        visit, result = self.classify_text(
            'Feeling generally unwell',
            urgency_hint=PatientVisit.UrgencyHint.CRITICAL,
        )
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.EMERGENCY_ATTENTION)
        self.assertEqual(result.predicted_urgency,
                         PatientVisit.UrgencyHint.CRITICAL)

    def test_critical_hint_does_not_override_admin_billing(self):
        visit, result = self.classify_text(
            'Need a refund for a duplicate bill',
            urgency_hint=PatientVisit.UrgencyHint.CRITICAL,
        )
        self.assertEqual(result.predicted_lane.code,
                         ServiceLane.Code.ADMIN_BILLING_HELP)

    def test_missing_service_lane_raises_clear_error(self):
        self.lanes[ServiceLane.Code.GENERAL_CONSULTATION].delete()
        visit = make_intake_visit(self.patient, 'Mild headache for two days')
        with self.assertRaises(ValidationError):
            ClassificationService.classify_visit(visit)

    def test_classify_updates_visit_service_lane(self):
        visit, result = self.classify_text('Came for a blood test today')
        visit.refresh_from_db()
        self.assertEqual(visit.service_lane, result.predicted_lane)

    def test_classify_updates_visit_urgency_hint(self):
        visit, result = self.classify_text('Sudden chest pain while walking')
        visit.refresh_from_db()
        self.assertEqual(visit.urgency_hint, PatientVisit.UrgencyHint.HIGH)

    def test_classify_sets_department_from_lane_default(self):
        dept = make_department(code='GEN_CONSULT', name='General Consultation Desk')
        lane = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        lane.default_department = dept
        lane.save()
        visit, result = self.classify_text('Mild headache for two days')
        visit.refresh_from_db()
        self.assertEqual(visit.department, dept)

    def test_classify_does_not_modify_priority_score(self):
        visit = make_intake_visit(self.patient, 'Came for a blood test today',
                                  priority_score=7)
        ClassificationService.classify_visit(visit)
        visit.refresh_from_db()
        self.assertEqual(visit.priority_score, 7)

    def test_previous_current_classification_is_replaced(self):
        visit = make_intake_visit(self.patient, 'Came for a blood test today')
        first = ClassificationService.classify_visit(visit)
        second = ClassificationService.classify_visit(visit)
        first.refresh_from_db()
        self.assertFalse(first.is_current)
        self.assertTrue(second.is_current)
        self.assertEqual(
            ClassificationResult.objects.filter(visit=visit, is_current=True).count(),
            1,
        )

    def test_apply_to_visit_false_leaves_visit_unchanged(self):
        visit = make_intake_visit(self.patient, 'Came for a blood test today')
        result = ClassificationService.classify_visit(visit, apply_to_visit=False)
        visit.refresh_from_db()
        self.assertIsNone(visit.service_lane)
        self.assertEqual(visit.urgency_hint, PatientVisit.UrgencyHint.UNKNOWN)
        self.assertIsNotNone(result.pk)

    def test_classification_creates_audit_log(self):
        self.classify_text('Came for a blood test today')
        self.assertTrue(
            AuditLog.objects.filter(
                action='VISIT_CLASSIFICATION_GENERATED',
            ).exists()
        )


# ============================================================
# Classify visit API
# ============================================================

class ClassifyVisitAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.visit = make_intake_visit(self.patient, 'Came for a blood test today')
        self.url = reverse('api:classify_visit', args=[self.visit.pk])

    def test_anonymous_user_is_denied(self):
        response = self.client.post(self.url, {}, format='json')
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_provider_user_is_denied(self):
        provider = User.objects.create_user(
            username='cls_provider', password='pass123',
            role=User.Role.PROVIDER,
        )
        self.client.force_authenticate(user=provider)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_diagnostic_staff_user_is_denied(self):
        diagnostic = User.objects.create_user(
            username='cls_diagnostic', password='pass123',
            role=User.Role.DIAGNOSTIC_STAFF,
        )
        self.client.force_authenticate(user=diagnostic)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_classify_allowed_roles_can_classify(self):
        for role in (User.Role.ADMIN, User.Role.FRONT_DESK,
                     User.Role.TRIAGE_NURSE):
            user = User.objects.create_user(
                username=f'cls_{role.lower()}', password='pass123', role=role,
            )
            self.client.force_authenticate(user=user)
            response = self.client.post(self.url, {}, format='json')
            self.assertEqual(
                response.status_code, status.HTTP_201_CREATED,
                msg=f'Role {role} should be able to classify.',
            )

    def test_response_shape(self):
        nurse = User.objects.create_user(
            username='cls_nurse_shape', password='pass123',
            role=User.Role.TRIAGE_NURSE,
        )
        self.client.force_authenticate(user=nurse)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data
        self.assertEqual(data['visit'], self.visit.pk)
        self.assertEqual(data['visit_code'], self.visit.visit_code)
        self.assertEqual(data['predicted_lane']['code'],
                         ServiceLane.Code.DIAGNOSTIC_TEST)
        self.assertIn('name', data['predicted_lane'])
        self.assertIsInstance(data['confidence'], float)
        self.assertEqual(data['method'], 'RULE_BASED')
        self.assertEqual(data['model_version'], 'rules-v1')
        self.assertTrue(data['is_current'])
        self.assertIn('rule', data['explanation'])
        self.assertIn('created_at', data)

    def test_endpoint_updates_visit_fields(self):
        officer = User.objects.create_user(
            username='cls_front_desk_upd', password='pass123',
            role=User.Role.FRONT_DESK,
        )
        self.client.force_authenticate(user=officer)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.service_lane.code,
                         ServiceLane.Code.DIAGNOSTIC_TEST)
        self.assertEqual(self.visit.urgency_hint, PatientVisit.UrgencyHint.MEDIUM)

    def test_unknown_visit_returns_404(self):
        admin = User.objects.create_user(
            username='cls_admin_404', password='pass123', role=User.Role.ADMIN,
        )
        self.client.force_authenticate(user=admin)
        url = reverse('api:classify_visit', args=[99999])
        response = self.client.post(url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


# ============================================================
# WaitTimeEstimate model
# ============================================================

class WaitTimeEstimateModelTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.dept = make_department()
        self.visit = make_intake_visit(self.patient, 'Operational intake note',
                                       department=self.dept)
        self.entry = QueueEntry.objects.create(visit=self.visit,
                                               department=self.dept)

    def make_estimate(self, **kwargs):
        defaults = {
            'visit': self.visit,
            'department': self.dept,
            'queue_wait_minutes': 10,
            'service_minutes': 10,
            'total_minutes': 20,
            'inputs': {'patients_ahead': 1},
        }
        defaults.update(kwargs)
        return WaitTimeEstimate(**defaults)

    def test_can_create_valid_estimate(self):
        estimate = self.make_estimate(queue_entry=self.entry)
        estimate.full_clean()
        estimate.save()
        self.assertEqual(estimate.method,
                         WaitTimeEstimate.Method.DETERMINISTIC_V1)

    def test_queue_wait_minutes_cannot_be_negative(self):
        estimate = self.make_estimate(queue_wait_minutes=-1)
        with self.assertRaises(ValidationError):
            estimate.full_clean()

    def test_service_minutes_must_be_positive(self):
        estimate = self.make_estimate(service_minutes=0)
        with self.assertRaises(ValidationError):
            estimate.full_clean()

    def test_total_minutes_must_be_positive(self):
        estimate = self.make_estimate(total_minutes=0)
        with self.assertRaises(ValidationError):
            estimate.full_clean()

    def test_total_minutes_cannot_be_less_than_service_minutes(self):
        estimate = self.make_estimate(total_minutes=5, service_minutes=10)
        with self.assertRaises(ValidationError):
            estimate.full_clean()

    def test_inputs_cannot_be_empty(self):
        estimate = self.make_estimate(inputs={})
        with self.assertRaises(ValidationError):
            estimate.full_clean()

    def test_queue_entry_visit_mismatch_rejected(self):
        other_visit = make_intake_visit(self.patient, 'Other note',
                                        visit_code='CFV-000099',
                                        department=self.dept)
        other_entry = QueueEntry.objects.create(visit=other_visit,
                                                department=self.dept)
        estimate = self.make_estimate(queue_entry=other_entry)
        with self.assertRaises(ValidationError):
            estimate.full_clean()

    def test_queue_entry_department_mismatch_rejected(self):
        other_dept = make_department(code='OTHER_DEPT', name='Other')
        estimate = self.make_estimate(department=other_dept,
                                      queue_entry=self.entry)
        with self.assertRaises(ValidationError):
            estimate.full_clean()

    def test_str_is_useful(self):
        estimate = self.make_estimate()
        estimate.save()
        text = str(estimate)
        self.assertIn(self.visit.visit_code, text)
        self.assertIn('20', text)


# ============================================================
# PriorityQueueService
# ============================================================

class PriorityQueueServiceTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        self.now = timezone.now()
        self.general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        self.emergency = self.lanes[ServiceLane.Code.EMERGENCY_ATTENTION]

    def make_scored_visit(self, visit_code, lane=None, waited_minutes=0, **kwargs):
        return make_intake_visit(
            self.patient, 'Operational intake note', visit_code=visit_code,
            service_lane=lane,
            arrival_time=self.now - timedelta(minutes=waited_minutes),
            **kwargs,
        )

    def score(self, visit, **kwargs):
        return PriorityQueueService.calculate_priority_score(
            visit, now=self.now, **kwargs,
        )

    def test_emergency_lane_gets_tier_0(self):
        visit = self.make_scored_visit('CFV-000001', lane=self.emergency)
        self.assertEqual(self.score(visit)['tier'], 0)

    def test_critical_urgency_gets_tier_0(self):
        visit = self.make_scored_visit(
            'CFV-000002', lane=self.general,
            urgency_hint=PatientVisit.UrgencyHint.CRITICAL,
        )
        self.assertEqual(self.score(visit)['tier'], 0)

    def test_normal_visit_gets_tier_1(self):
        visit = self.make_scored_visit('CFV-000003', lane=self.general)
        self.assertEqual(self.score(visit)['tier'], 1)

    def test_waiting_time_increases_score(self):
        fresh = self.make_scored_visit('CFV-000004', lane=self.general)
        waited = self.make_scored_visit('CFV-000005', lane=self.general,
                                        waited_minutes=60)
        fresh_score = self.score(fresh)['score']
        waited_score = self.score(waited)['score']
        self.assertEqual(waited_score - fresh_score, 30)

    def test_risk_flag_increases_score(self):
        plain = self.make_scored_visit('CFV-000006', lane=self.general)
        risky = self.make_scored_visit('CFV-000007', lane=self.general,
                                       risk_flag=True)
        self.assertEqual(
            self.score(risky)['score'] - self.score(plain)['score'], 25,
        )

    def test_appointment_increases_score(self):
        walk_in = self.make_scored_visit('CFV-000008', lane=self.general)
        appointment = self.make_scored_visit(
            'CFV-000009', lane=self.general,
            visit_type=PatientVisit.VisitType.APPOINTMENT,
        )
        self.assertEqual(
            self.score(appointment)['score'] - self.score(walk_in)['score'], 10,
        )

    def test_department_load_penalty_reduces_score(self):
        for code in ('CFV-000010', 'CFV-000011'):
            other = self.make_scored_visit(code, lane=self.general,
                                           department=self.dept)
            QueueEntry.objects.create(visit=other, department=self.dept)
        target = self.make_scored_visit('CFV-000012', lane=self.general,
                                        department=self.dept)
        result = self.score(target, department=self.dept)
        self.assertEqual(result['breakdown']['department_load'], 2)
        self.assertEqual(result['score'], self.general.base_priority - 4)

    def test_score_never_below_zero(self):
        lane = self.lanes[ServiceLane.Code.REPORT_REVIEW]
        lane.base_priority = 1
        lane.save()
        other = self.make_scored_visit('CFV-000013', lane=self.general,
                                       department=self.dept)
        QueueEntry.objects.create(visit=other, department=self.dept)
        target = self.make_scored_visit('CFV-000014', lane=lane,
                                        department=self.dept)
        result = self.score(target, department=self.dept)
        self.assertEqual(result['breakdown']['raw_score'], -1)
        self.assertEqual(result['score'], 0)

    def test_recalculate_updates_visit_priority_score(self):
        visit = self.make_scored_visit('CFV-000015', lane=self.general,
                                       risk_flag=True)
        result = PriorityQueueService.recalculate_visit_priority(
            visit, now=self.now,
        )
        visit.refresh_from_db()
        self.assertEqual(visit.priority_score, result['score'])
        self.assertGreater(visit.priority_score, 0)

    def test_recalculate_updates_active_queue_entry(self):
        visit = self.make_scored_visit('CFV-000016', lane=self.general,
                                       department=self.dept)
        entry = QueueEntry.objects.create(visit=visit, department=self.dept)
        result = PriorityQueueService.recalculate_visit_priority(
            visit, now=self.now,
        )
        entry.refresh_from_db()
        self.assertEqual(entry.priority_score, result['score'])

    def test_recalculate_creates_audit_log(self):
        visit = self.make_scored_visit('CFV-000017', lane=self.general)
        PriorityQueueService.recalculate_visit_priority(visit, now=self.now)
        self.assertTrue(
            AuditLog.objects.filter(
                action='VISIT_PRIORITY_RECALCULATED',
            ).exists()
        )

    def test_ordered_queue_puts_emergency_first(self):
        normal = self.make_scored_visit('CFV-000020', lane=self.general,
                                        waited_minutes=300,
                                        department=self.dept)
        QueueEntry.objects.create(
            visit=normal, department=self.dept,
            enqueued_at=self.now - timedelta(minutes=300),
        )
        emergency = self.make_scored_visit('CFV-000021', lane=self.emergency,
                                           department=self.dept)
        QueueEntry.objects.create(visit=emergency, department=self.dept,
                                  enqueued_at=self.now)
        items = PriorityQueueService.get_ordered_queue(
            department=self.dept, now=self.now,
        )
        # The waited normal visit has the higher raw score, but the emergency
        # visit is tier 0 and is always served first.
        self.assertGreater(items[1]['score'], items[0]['score'])
        self.assertEqual(items[0]['visit'], emergency)

    def test_ordered_queue_higher_score_first_within_tier(self):
        plain = self.make_scored_visit('CFV-000022', lane=self.general,
                                       department=self.dept)
        QueueEntry.objects.create(
            visit=plain, department=self.dept,
            enqueued_at=self.now - timedelta(minutes=10),
        )
        risky = self.make_scored_visit('CFV-000023', lane=self.general,
                                       risk_flag=True, department=self.dept)
        QueueEntry.objects.create(visit=risky, department=self.dept,
                                  enqueued_at=self.now)
        items = PriorityQueueService.get_ordered_queue(
            department=self.dept, now=self.now,
        )
        # The risk-flagged visit was enqueued later but scores higher.
        self.assertEqual(items[0]['visit'], risky)

    def test_ordered_queue_tie_breaker_enqueued_at(self):
        earlier = self.make_scored_visit('CFV-000032', lane=self.general,
                                         department=self.dept)
        QueueEntry.objects.create(
            visit=earlier, department=self.dept,
            enqueued_at=self.now - timedelta(minutes=10),
        )
        later = self.make_scored_visit('CFV-000031', lane=self.general,
                                       department=self.dept)
        QueueEntry.objects.create(
            visit=later, department=self.dept,
            enqueued_at=self.now - timedelta(minutes=5),
        )
        items = PriorityQueueService.get_ordered_queue(
            department=self.dept, now=self.now,
        )
        # Scores are equal; the earlier-enqueued entry wins even though its
        # visit code sorts later.
        self.assertEqual(items[0]['visit'], earlier)

    def test_ordered_queue_tie_breaker_visit_code(self):
        enqueued_at = self.now - timedelta(minutes=10)
        second = self.make_scored_visit('CFV-000042', lane=self.general,
                                        department=self.dept)
        QueueEntry.objects.create(visit=second, department=self.dept,
                                  enqueued_at=enqueued_at)
        first = self.make_scored_visit('CFV-000041', lane=self.general,
                                       department=self.dept)
        QueueEntry.objects.create(visit=first, department=self.dept,
                                  enqueued_at=enqueued_at)
        items = PriorityQueueService.get_ordered_queue(
            department=self.dept, now=self.now,
        )
        self.assertEqual(items[0]['visit'], first)
        self.assertEqual(items[1]['visit'], second)

    def test_filter_by_department(self):
        other_dept = make_department(code='OTHER_DEPT', name='Other')
        in_dept = self.make_scored_visit('CFV-000050', lane=self.general,
                                         department=self.dept)
        QueueEntry.objects.create(visit=in_dept, department=self.dept)
        elsewhere = self.make_scored_visit('CFV-000051', lane=self.general,
                                           department=other_dept)
        QueueEntry.objects.create(visit=elsewhere, department=other_dept)
        items = PriorityQueueService.get_ordered_queue(
            department=self.dept, now=self.now,
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['visit'], in_dept)

    def test_filter_by_service_lane(self):
        follow_up = self.lanes[ServiceLane.Code.FOLLOW_UP_VISIT]
        general_visit = self.make_scored_visit('CFV-000052', lane=self.general,
                                               department=self.dept)
        QueueEntry.objects.create(visit=general_visit, department=self.dept,
                                  service_lane=self.general)
        follow_visit = self.make_scored_visit('CFV-000053', lane=follow_up,
                                              department=self.dept)
        QueueEntry.objects.create(visit=follow_visit, department=self.dept,
                                  service_lane=follow_up)
        items = PriorityQueueService.get_ordered_queue(
            service_lane=follow_up, now=self.now,
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['visit'], follow_visit)


# ============================================================
# WaitTimeService
# ============================================================

class WaitTimeServiceTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        self.now = timezone.now()
        self.general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]

    def make_queued_visit(self, visit_code, lane=None, enqueued_offset=0,
                          dept=None, **kwargs):
        dept = dept or self.dept
        lane = lane if lane is not None else self.general
        visit = make_intake_visit(
            self.patient, 'Operational intake note', visit_code=visit_code,
            service_lane=lane, department=dept, arrival_time=self.now, **kwargs,
        )
        entry = QueueEntry.objects.create(
            visit=visit, department=dept, service_lane=lane,
            enqueued_at=self.now - timedelta(minutes=enqueued_offset),
        )
        return visit, entry

    def test_uses_visit_department_when_not_explicit(self):
        visit, _ = self.make_queued_visit('CFV-000001')
        estimate = WaitTimeService.estimate_wait_time(visit, now=self.now)
        self.assertEqual(estimate.department, self.dept)

    def test_uses_queue_entry_department_when_provided(self):
        other_dept = make_department(code='OTHER_DEPT', name='Other')
        visit = make_intake_visit(self.patient, 'Operational intake note',
                                  service_lane=self.general)
        entry = QueueEntry.objects.create(visit=visit, department=other_dept,
                                          enqueued_at=self.now)
        estimate = WaitTimeService.estimate_wait_time(
            visit, queue_entry=entry, now=self.now,
        )
        self.assertEqual(estimate.department, other_dept)

    def test_missing_department_rejected(self):
        visit = make_intake_visit(self.patient, 'Operational intake note')
        with self.assertRaises(ValidationError):
            WaitTimeService.estimate_wait_time(visit, now=self.now)

    def test_queue_entry_visit_mismatch_rejected(self):
        visit, _ = self.make_queued_visit('CFV-000002')
        other_visit, other_entry = self.make_queued_visit(
            'CFV-000003', dept=make_department(code='D2', name='Dept 2'),
        )
        with self.assertRaises(ValidationError):
            WaitTimeService.estimate_wait_time(
                visit, queue_entry=other_entry, now=self.now,
            )

    def test_zero_wait_when_no_patients_ahead(self):
        visit, _ = self.make_queued_visit('CFV-000004')
        estimate = WaitTimeService.estimate_wait_time(visit, now=self.now)
        self.assertEqual(estimate.queue_wait_minutes, 0)
        self.assertEqual(estimate.inputs['patients_ahead'], 0)

    def test_wait_based_on_patients_ahead_and_capacity(self):
        cap_dept = make_department(code='CAP2', name='Two Counters',
                                   parallel_capacity=2)
        self.make_queued_visit('CFV-000005', dept=cap_dept, enqueued_offset=20)
        self.make_queued_visit('CFV-000006', dept=cap_dept, enqueued_offset=10)
        target, _ = self.make_queued_visit('CFV-000007', dept=cap_dept)
        estimate = WaitTimeService.estimate_wait_time(target, now=self.now)
        # Two visits ahead at 10 lane minutes each = 20, over capacity 2 = 10.
        self.assertEqual(estimate.inputs['patients_ahead'], 2)
        self.assertEqual(estimate.queue_wait_minutes, 10)
        self.assertEqual(estimate.total_minutes, 10 + 10)

    def test_uses_provider_average_minutes(self):
        provider = make_provider(self.dept, username='wt_provider',
                                 average_consultation_minutes=7)
        visit = make_intake_visit(
            self.patient, 'Operational intake note', service_lane=self.general,
            department=self.dept, assigned_provider=provider,
            arrival_time=self.now,
        )
        QueueEntry.objects.create(visit=visit, department=self.dept,
                                  enqueued_at=self.now)
        estimate = WaitTimeService.estimate_wait_time(visit, now=self.now)
        self.assertEqual(estimate.service_minutes, 7)
        self.assertIn('assigned_provider',
                      estimate.inputs['service_minutes_source'])

    def test_falls_back_to_service_lane_minutes(self):
        diagnostic = self.lanes[ServiceLane.Code.DIAGNOSTIC_TEST]
        visit, _ = self.make_queued_visit('CFV-000008', lane=diagnostic)
        estimate = WaitTimeService.estimate_wait_time(visit, now=self.now)
        self.assertEqual(estimate.service_minutes,
                         diagnostic.base_service_minutes)
        self.assertIn('service_lane', estimate.inputs['service_minutes_source'])

    def test_falls_back_to_department_minutes(self):
        plain_dept = make_department(code='PLAIN', name='Plain Desk',
                                     base_service_minutes=12)
        visit = make_intake_visit(self.patient, 'Operational intake note',
                                  department=plain_dept, arrival_time=self.now)
        QueueEntry.objects.create(visit=visit, department=plain_dept,
                                  enqueued_at=self.now)
        estimate = WaitTimeService.estimate_wait_time(visit, now=self.now)
        self.assertEqual(estimate.service_minutes, 12)
        self.assertIn('department', estimate.inputs['service_minutes_source'])

    def test_persist_true_creates_estimate(self):
        visit, _ = self.make_queued_visit('CFV-000009')
        estimate = WaitTimeService.estimate_wait_time(visit, now=self.now)
        self.assertIsInstance(estimate, WaitTimeEstimate)
        self.assertEqual(WaitTimeEstimate.objects.count(), 1)

    def test_persist_false_does_not_create_row(self):
        visit, _ = self.make_queued_visit('CFV-000010')
        outcome = WaitTimeService.estimate_wait_time(
            visit, persist=False, now=self.now,
        )
        self.assertIsInstance(outcome, dict)
        self.assertEqual(WaitTimeEstimate.objects.count(), 0)
        self.assertIn('total_minutes', outcome)

    def test_inputs_json_contents(self):
        visit, _ = self.make_queued_visit('CFV-000011')
        estimate = WaitTimeService.estimate_wait_time(visit, now=self.now)
        for key in ('patients_ahead', 'parallel_capacity',
                    'service_minutes_source', 'calculation', 'position_basis'):
            self.assertIn(key, estimate.inputs)

    def test_estimate_creates_audit_log(self):
        visit, _ = self.make_queued_visit('CFV-000012')
        WaitTimeService.estimate_wait_time(visit, now=self.now)
        self.assertTrue(
            AuditLog.objects.filter(action='WAIT_ESTIMATE_GENERATED').exists()
        )


# ============================================================
# Queue / priority / wait-estimate API
# ============================================================

class QueueAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        self.now = timezone.now()
        general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        emergency = self.lanes[ServiceLane.Code.EMERGENCY_ATTENTION]

        self.normal_visit = make_intake_visit(
            self.patient, 'Operational intake note', visit_code='CFV-000001',
            service_lane=general, department=self.dept, arrival_time=self.now,
        )
        QueueEntry.objects.create(
            visit=self.normal_visit, department=self.dept, service_lane=general,
            enqueued_at=self.now - timedelta(minutes=30),
        )
        self.emergency_visit = make_intake_visit(
            self.patient, 'Severe bleeding reported', visit_code='CFV-000002',
            service_lane=emergency, department=self.dept,
            arrival_time=self.now,
        )
        QueueEntry.objects.create(
            visit=self.emergency_visit, department=self.dept,
            service_lane=emergency, enqueued_at=self.now,
        )
        self.url = reverse('api:queue')

    def staff_login(self, username='queue_staff', role=None):
        user = User.objects.create_user(
            username=username, password='pass123',
            role=role or User.Role.FRONT_DESK,
        )
        self.client.force_authenticate(user=user)
        return user

    def test_anonymous_denied(self):
        response = self.client.get(self.url)
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_staff_role_allowed(self):
        self.staff_login()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_queue_response_shape_and_order(self):
        self.staff_login()
        response = self.client.get(self.url, {'department': self.dept.pk})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        first = response.data['results'][0]
        # Emergency lane is tier 0 and comes first.
        self.assertEqual(first['visit_code'], self.emergency_visit.visit_code)
        self.assertEqual(first['tier'], 0)
        for key in ('queue_entry', 'visit', 'visit_code', 'patient_code',
                    'department', 'service_lane', 'state', 'priority_score',
                    'tier', 'breakdown', 'enqueued_at'):
            self.assertIn(key, first)
        self.assertEqual(first['department']['code'], self.dept.code)
        self.assertEqual(first['patient_code'], self.patient.patient_code)


class RecalculatePriorityAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        self.visit = make_intake_visit(
            self.patient, 'Operational intake note', service_lane=general,
            department=self.dept, risk_flag=True,
        )
        self.url = reverse('api:recalculate_priority', args=[self.visit.pk])
        self.staff = User.objects.create_user(
            username='recalc_nurse', password='pass123',
            role=User.Role.TRIAGE_NURSE,
        )

    def test_recalculate_updates_visit_score(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ('visit', 'visit_code', 'priority_score', 'tier', 'breakdown'):
            self.assertIn(key, response.data)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.priority_score,
                         response.data['priority_score'])
        self.assertGreater(self.visit.priority_score, 0)

    def test_anonymous_denied(self):
        response = self.client.post(self.url, {}, format='json')
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )


class WaitEstimateAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        self.visit = make_intake_visit(
            self.patient, 'Operational intake note', service_lane=general,
            department=self.dept,
        )
        self.entry = QueueEntry.objects.create(
            visit=self.visit, department=self.dept, service_lane=general,
        )
        self.url = reverse('api:wait_estimate', args=[self.visit.pk])
        self.staff = User.objects.create_user(
            username='wait_diag_staff', password='pass123',
            role=User.Role.DIAGNOSTIC_STAFF,
        )

    def test_creates_estimate_and_response_shape(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.data
        self.assertIsNotNone(data['id'])
        self.assertEqual(data['visit'], self.visit.pk)
        self.assertEqual(data['visit_code'], self.visit.visit_code)
        self.assertEqual(data['department']['code'], self.dept.code)
        self.assertEqual(data['method'], 'DETERMINISTIC_V1')
        for key in ('queue_wait_minutes', 'service_minutes', 'total_minutes',
                    'inputs', 'created_at'):
            self.assertIn(key, data)
        self.assertEqual(WaitTimeEstimate.objects.count(), 1)

    def test_persist_false_returns_data_without_row(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, {'persist': False}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data['id'])
        self.assertIn('total_minutes', response.data)
        self.assertEqual(WaitTimeEstimate.objects.count(), 0)

    def test_queue_entry_visit_mismatch_returns_400(self):
        other_visit = make_intake_visit(
            self.patient, 'Other note', visit_code='CFV-000099',
            department=self.dept,
        )
        other_entry = QueueEntry.objects.create(visit=other_visit,
                                                department=self.dept)
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(
            self.url, {'queue_entry': other_entry.pk}, format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_anonymous_denied(self):
        response = self.client.post(self.url, {}, format='json')
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )


# ---------------------------------------------------------------------------
# Flow-plan helpers
# ---------------------------------------------------------------------------
def make_flow_plan(visit, total_expected_minutes=10, **kwargs):
    return VisitFlowPlan.objects.create(
        visit=visit, total_expected_minutes=total_expected_minutes, **kwargs,
    )


def make_step(flow_plan, sequence=1, label='Registration',
              step_type=DiagnosticStep.StepType.REGISTRATION,
              expected_minutes=5, **kwargs):
    return DiagnosticStep.objects.create(
        flow_plan=flow_plan, sequence=sequence, step_type=step_type,
        label=label, expected_minutes=expected_minutes, **kwargs,
    )


# Expected flow templates, mirrored from the flow-template definitions in DiagnosticFlowService.
EXPECTED_TEMPLATES = {
    ServiceLane.Code.EMERGENCY_ATTENTION: [
        ('URGENT_REVIEW', 'Urgent Review Desk', 5),
        ('EMERGENCY_DESK', 'Emergency Desk', 15),
    ],
    ServiceLane.Code.GENERAL_CONSULTATION: [
        ('REGISTRATION', 'Registration', 5),
        ('DOCTOR_CONSULTATION', 'Doctor Consultation', 12),
    ],
    ServiceLane.Code.FOLLOW_UP_VISIT: [
        ('REGISTRATION', 'Registration', 5),
        ('DOCTOR_CONSULTATION', 'Follow-up Consultation', 10),
    ],
    ServiceLane.Code.DIAGNOSTIC_TEST: [
        ('REGISTRATION', 'Registration', 5),
        ('PAYMENT', 'Payment Counter', 5),
        ('SAMPLE_COLLECTION', 'Sample Collection', 10),
        ('REPORT_COLLECTION', 'Report Collection', 20),
        ('DOCTOR_REVIEW', 'Doctor Review', 10),
    ],
    ServiceLane.Code.REPORT_REVIEW: [
        ('REGISTRATION', 'Registration', 5),
        ('REPORT_COLLECTION', 'Report Review Desk', 8),
        ('DOCTOR_REVIEW', 'Doctor Review', 10),
    ],
    ServiceLane.Code.MEDICATION_REFILL: [
        ('REGISTRATION', 'Registration', 5),
        ('PHARMACY', 'Medication Refill Desk', 8),
    ],
    ServiceLane.Code.ADMIN_BILLING_HELP: [
        ('REGISTRATION', 'Registration', 5),
        ('ADMIN_BILLING', 'Admin/Billing Desk', 10),
    ],
}


# ============================================================
# VisitFlowPlan model
# ============================================================

class VisitFlowPlanModelTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.visit = make_intake_visit(self.patient, 'Operational intake note')

    def test_can_create_valid_flow_plan(self):
        plan = make_flow_plan(self.visit, total_expected_minutes=17)
        self.assertEqual(plan.method, VisitFlowPlan.Method.RULE_BASED_V1)
        self.assertTrue(plan.is_current)

    def test_total_expected_minutes_must_be_positive(self):
        plan = VisitFlowPlan(visit=self.visit, total_expected_minutes=0)
        with self.assertRaises(ValidationError):
            plan.full_clean()

    def test_one_plan_per_visit_is_enforced(self):
        make_flow_plan(self.visit)
        with self.assertRaises(IntegrityError):
            make_flow_plan(self.visit)

    def test_str_is_useful(self):
        plan = make_flow_plan(self.visit, total_expected_minutes=50)
        text = str(plan)
        self.assertIn(self.visit.visit_code, text)
        self.assertIn('50', text)


# ============================================================
# DiagnosticStep model
# ============================================================

class DiagnosticStepModelTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.dept = make_department()
        self.visit = make_intake_visit(self.patient, 'Operational intake note',
                                       department=self.dept)
        self.plan = make_flow_plan(self.visit)

    def test_can_create_valid_step(self):
        step = make_step(self.plan)
        self.assertEqual(step.status, DiagnosticStep.Status.PENDING)

    def test_sequence_must_be_positive(self):
        step = DiagnosticStep(
            flow_plan=self.plan, sequence=0,
            step_type=DiagnosticStep.StepType.REGISTRATION,
            label='Registration', expected_minutes=5,
        )
        with self.assertRaises(ValidationError):
            step.full_clean()

    def test_expected_minutes_must_be_positive(self):
        step = DiagnosticStep(
            flow_plan=self.plan, sequence=1,
            step_type=DiagnosticStep.StepType.REGISTRATION,
            label='Registration', expected_minutes=0,
        )
        with self.assertRaises(ValidationError):
            step.full_clean()

    def test_label_cannot_be_blank(self):
        step = DiagnosticStep(
            flow_plan=self.plan, sequence=1,
            step_type=DiagnosticStep.StepType.REGISTRATION,
            label='   ', expected_minutes=5,
        )
        with self.assertRaises(ValidationError):
            step.full_clean()

    def test_flow_plan_sequence_uniqueness_is_enforced(self):
        make_step(self.plan, sequence=1)
        with self.assertRaises(IntegrityError):
            make_step(self.plan, sequence=1, label='Duplicate')

    def test_queue_entry_visit_mismatch_rejected(self):
        other_visit = make_intake_visit(self.patient, 'Other note',
                                        visit_code='CFV-000099',
                                        department=self.dept)
        other_entry = QueueEntry.objects.create(visit=other_visit,
                                                department=self.dept)
        step = DiagnosticStep(
            flow_plan=self.plan, sequence=1,
            step_type=DiagnosticStep.StepType.REGISTRATION,
            label='Registration', expected_minutes=5,
            queue_entry=other_entry,
        )
        with self.assertRaises(ValidationError):
            step.full_clean()

    def test_department_queue_entry_mismatch_rejected(self):
        other_dept = make_department(code='OTHER_DEPT', name='Other')
        entry = QueueEntry.objects.create(visit=self.visit,
                                          department=self.dept)
        step = DiagnosticStep(
            flow_plan=self.plan, sequence=1,
            step_type=DiagnosticStep.StepType.REGISTRATION,
            label='Registration', expected_minutes=5,
            department=other_dept, queue_entry=entry,
        )
        with self.assertRaises(ValidationError):
            step.full_clean()

    def test_started_at_invalid_when_pending(self):
        step = DiagnosticStep(
            flow_plan=self.plan, sequence=1,
            step_type=DiagnosticStep.StepType.REGISTRATION,
            label='Registration', expected_minutes=5,
            status=DiagnosticStep.Status.PENDING, started_at=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            step.full_clean()

    def test_completed_at_invalid_when_in_progress(self):
        step = DiagnosticStep(
            flow_plan=self.plan, sequence=1,
            step_type=DiagnosticStep.StepType.REGISTRATION,
            label='Registration', expected_minutes=5,
            status=DiagnosticStep.Status.IN_PROGRESS,
            started_at=timezone.now(), completed_at=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            step.full_clean()

    def test_ordering_is_sequence_ascending(self):
        second = make_step(self.plan, sequence=2, label='Second')
        first = make_step(self.plan, sequence=1, label='First')
        steps = list(self.plan.steps.all())
        self.assertEqual(steps[0], first)
        self.assertEqual(steps[1], second)

    def test_str_is_useful(self):
        step = make_step(self.plan, sequence=3, label='Payment Counter')
        text = str(step)
        self.assertIn(self.visit.visit_code, text)
        self.assertIn('3', text)
        self.assertIn('Payment Counter', text)


# ============================================================
# DiagnosticFlowService
# ============================================================

class DiagnosticFlowServiceTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        self.now = timezone.now()

    def make_lane_visit(self, lane_code, visit_code='CFV-000001', **kwargs):
        return make_intake_visit(
            self.patient, 'Operational intake note', visit_code=visit_code,
            service_lane=self.lanes[lane_code], **kwargs,
        )

    def assert_template(self, lane_code):
        visit = self.make_lane_visit(lane_code)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        expected = EXPECTED_TEMPLATES[lane_code]
        steps = list(plan.steps.all())
        self.assertEqual(len(steps), len(expected))
        for index, (step_type, label, minutes) in enumerate(expected):
            self.assertEqual(steps[index].sequence, index + 1)
            self.assertEqual(steps[index].step_type, step_type)
            self.assertEqual(steps[index].label, label)
            self.assertEqual(steps[index].expected_minutes, minutes)
        self.assertEqual(
            plan.total_expected_minutes,
            sum(minutes for _, _, minutes in expected),
        )

    def test_missing_service_lane_raises(self):
        visit = make_intake_visit(self.patient, 'Operational intake note')
        with self.assertRaises(ValidationError):
            DiagnosticFlowService.generate_flow_plan(visit)

    def test_emergency_attention_flow(self):
        self.assert_template(ServiceLane.Code.EMERGENCY_ATTENTION)

    def test_general_consultation_flow(self):
        self.assert_template(ServiceLane.Code.GENERAL_CONSULTATION)

    def test_follow_up_visit_flow(self):
        self.assert_template(ServiceLane.Code.FOLLOW_UP_VISIT)

    def test_diagnostic_test_flow(self):
        self.assert_template(ServiceLane.Code.DIAGNOSTIC_TEST)

    def test_report_review_flow(self):
        self.assert_template(ServiceLane.Code.REPORT_REVIEW)

    def test_medication_refill_flow(self):
        self.assert_template(ServiceLane.Code.MEDICATION_REFILL)

    def test_admin_billing_flow(self):
        self.assert_template(ServiceLane.Code.ADMIN_BILLING_HELP)

    def test_total_expected_minutes_equals_sum(self):
        visit = self.make_lane_visit(ServiceLane.Code.DIAGNOSTIC_TEST)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        self.assertEqual(plan.total_expected_minutes, 50)

    def test_department_bound_steps_use_visit_department(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION,
                                     department=self.dept)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        steps = list(plan.steps.all())
        self.assertIsNone(steps[0].department)  # Registration is a shared desk
        self.assertEqual(steps[1].department, self.dept)  # Doctor consultation

    def test_replace_existing_true_replaces_plan_and_steps(self):
        visit = self.make_lane_visit(ServiceLane.Code.DIAGNOSTIC_TEST)
        first = DiagnosticFlowService.generate_flow_plan(visit)
        first_step_ids = set(first.steps.values_list('id', flat=True))
        second = DiagnosticFlowService.generate_flow_plan(visit)
        self.assertEqual(VisitFlowPlan.objects.filter(visit=visit).count(), 1)
        self.assertNotEqual(first.pk, second.pk)
        remaining_ids = set(DiagnosticStep.objects.values_list('id', flat=True))
        self.assertFalse(first_step_ids & remaining_ids)
        self.assertEqual(second.steps.count(), 5)

    def test_replace_existing_false_rejects_duplicate(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        DiagnosticFlowService.generate_flow_plan(visit)
        with self.assertRaises(ValidationError):
            DiagnosticFlowService.generate_flow_plan(visit,
                                                     replace_existing=False)

    def test_failed_regeneration_leaves_existing_plan_intact(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        step_count = plan.steps.count()
        with self.assertRaises(ValidationError):
            DiagnosticFlowService.generate_flow_plan(visit,
                                                     replace_existing=False)
        plan.refresh_from_db()
        self.assertEqual(plan.steps.count(), step_count)

    def test_advance_pending_to_in_progress(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        step = plan.steps.first()
        DiagnosticFlowService.advance_step(
            step, DiagnosticStep.Status.IN_PROGRESS, now=self.now,
        )
        step.refresh_from_db()
        self.assertEqual(step.status, DiagnosticStep.Status.IN_PROGRESS)
        self.assertEqual(step.started_at, self.now)
        self.assertIsNone(step.completed_at)

    def test_advance_in_progress_to_done(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        step = plan.steps.first()
        started = self.now - timedelta(minutes=5)
        DiagnosticFlowService.advance_step(
            step, DiagnosticStep.Status.IN_PROGRESS, now=started,
        )
        DiagnosticFlowService.advance_step(
            step, DiagnosticStep.Status.DONE, now=self.now,
        )
        step.refresh_from_db()
        self.assertEqual(step.status, DiagnosticStep.Status.DONE)
        self.assertEqual(step.started_at, started)
        self.assertEqual(step.completed_at, self.now)

    def test_advance_rejects_invalid_transition(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        step = plan.steps.first()
        with self.assertRaises(ValidationError):
            DiagnosticFlowService.advance_step(
                step, DiagnosticStep.Status.DONE, now=self.now,
            )

    def test_skip_from_pending_sets_completed_only(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        step = plan.steps.first()
        DiagnosticFlowService.advance_step(
            step, DiagnosticStep.Status.SKIPPED, now=self.now,
        )
        step.refresh_from_db()
        self.assertEqual(step.status, DiagnosticStep.Status.SKIPPED)
        self.assertIsNone(step.started_at)
        self.assertEqual(step.completed_at, self.now)

    def test_terminal_status_cannot_be_advanced(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        step = plan.steps.first()
        DiagnosticFlowService.advance_step(
            step, DiagnosticStep.Status.SKIPPED, now=self.now,
        )
        with self.assertRaises(ValidationError):
            DiagnosticFlowService.advance_step(
                step, DiagnosticStep.Status.IN_PROGRESS, now=self.now,
            )

    def test_sync_completes_visit_when_all_steps_done_or_skipped(self):
        visit = self.make_lane_visit(ServiceLane.Code.MEDICATION_REFILL)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        steps = list(plan.steps.all())
        DiagnosticFlowService.advance_step(
            steps[0], DiagnosticStep.Status.SKIPPED, now=self.now,
        )
        DiagnosticFlowService.advance_step(
            steps[1], DiagnosticStep.Status.IN_PROGRESS, now=self.now,
        )
        DiagnosticFlowService.advance_step(
            steps[1], DiagnosticStep.Status.DONE, now=self.now,
        )
        visit.refresh_from_db()
        self.assertEqual(visit.status, PatientVisit.Status.COMPLETED)
        self.assertIsNotNone(visit.completed_at)

    def test_sync_sets_in_diagnostic_for_diagnostic_step(self):
        visit = self.make_lane_visit(ServiceLane.Code.DIAGNOSTIC_TEST)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        sample_step = plan.steps.get(
            step_type=DiagnosticStep.StepType.SAMPLE_COLLECTION,
        )
        DiagnosticFlowService.advance_step(
            sample_step, DiagnosticStep.Status.IN_PROGRESS, now=self.now,
        )
        visit.refresh_from_db()
        self.assertEqual(visit.status, PatientVisit.Status.IN_DIAGNOSTIC)

    def test_sync_sets_in_service_for_consultation_step(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        consult = plan.steps.get(
            step_type=DiagnosticStep.StepType.DOCTOR_CONSULTATION,
        )
        DiagnosticFlowService.advance_step(
            consult, DiagnosticStep.Status.IN_PROGRESS, now=self.now,
        )
        visit.refresh_from_db()
        self.assertEqual(visit.status, PatientVisit.Status.IN_SERVICE)
        self.assertIsNotNone(visit.started_at)

    def test_sync_cancels_visit_when_all_steps_cancelled(self):
        visit = self.make_lane_visit(ServiceLane.Code.MEDICATION_REFILL)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        for step in plan.steps.all():
            DiagnosticFlowService.advance_step(
                step, DiagnosticStep.Status.CANCELLED, now=self.now,
            )
        visit.refresh_from_db()
        self.assertEqual(visit.status, PatientVisit.Status.CANCELLED)
        self.assertIsNotNone(visit.cancelled_at)

    def test_generate_creates_audit_log(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        DiagnosticFlowService.generate_flow_plan(visit)
        self.assertTrue(
            AuditLog.objects.filter(action='VISIT_FLOW_GENERATED').exists()
        )

    def test_advance_creates_audit_log(self):
        visit = self.make_lane_visit(ServiceLane.Code.GENERAL_CONSULTATION)
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        DiagnosticFlowService.advance_step(
            plan.steps.first(), DiagnosticStep.Status.IN_PROGRESS, now=self.now,
        )
        self.assertTrue(
            AuditLog.objects.filter(action='VISIT_FLOW_STEP_ADVANCED').exists()
        )


# ============================================================
# Flow-plan API
# ============================================================

class FlowPlanAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.visit = make_intake_visit(
            self.patient, 'Operational intake note',
            service_lane=self.lanes[ServiceLane.Code.DIAGNOSTIC_TEST],
        )
        self.url = reverse('api:flow_plan', args=[self.visit.pk])
        self.staff = User.objects.create_user(
            username='flow_diag_staff', password='pass123',
            role=User.Role.DIAGNOSTIC_STAFF,
        )

    def test_anonymous_denied(self):
        response = self.client.post(self.url, {}, format='json')
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_front_desk_denied(self):
        front_desk = User.objects.create_user(
            username='flow_front_desk', password='pass123',
            role=User.Role.FRONT_DESK,
        )
        self.client.force_authenticate(user=front_desk)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_generate_flow_plan(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(VisitFlowPlan.objects.filter(visit=self.visit).exists())

    def test_response_shape_includes_nested_steps(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, {}, format='json')
        data = response.data
        self.assertEqual(data['visit'], self.visit.pk)
        self.assertEqual(data['visit_code'], self.visit.visit_code)
        self.assertEqual(data['method'], 'RULE_BASED_V1')
        self.assertEqual(data['total_expected_minutes'], 50)
        self.assertTrue(data['is_current'])
        self.assertIn('generated_at', data)
        self.assertEqual(len(data['steps']), 5)
        first_step = data['steps'][0]
        for key in ('id', 'sequence', 'step_type', 'label', 'department',
                    'status', 'expected_minutes', 'started_at', 'completed_at'):
            self.assertIn(key, first_step)
        self.assertEqual(
            [step['sequence'] for step in data['steps']], [1, 2, 3, 4, 5],
        )

    def test_replace_existing_false_returns_400_when_plan_exists(self):
        self.client.force_authenticate(user=self.staff)
        first = self.client.post(self.url, {}, format='json')
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self.client.post(
            self.url, {'replace_existing': False}, format='json',
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)

    def test_regenerate_with_default_replaces_plan(self):
        self.client.force_authenticate(user=self.staff)
        self.client.post(self.url, {}, format='json')
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            VisitFlowPlan.objects.filter(visit=self.visit).count(), 1,
        )


# ============================================================
# Step-advance API
# ============================================================

class AdvanceStepAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.visit = make_intake_visit(
            self.patient, 'Operational intake note',
            service_lane=self.lanes[ServiceLane.Code.GENERAL_CONSULTATION],
        )
        self.plan = DiagnosticFlowService.generate_flow_plan(self.visit)
        self.step = self.plan.steps.first()
        self.url = reverse('api:advance_step', args=[self.step.pk])
        self.staff = User.objects.create_user(
            username='step_admin', password='pass123',
            role=User.Role.ADMIN,
        )

    def test_anonymous_denied(self):
        response = self.client.post(self.url, {'status': 'IN_PROGRESS'},
                                    format='json')
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_triage_nurse_denied(self):
        nurse = User.objects.create_user(
            username='step_triage_nurse', password='pass123',
            role=User.Role.TRIAGE_NURSE,
        )
        self.client.force_authenticate(user=nurse)
        response = self.client.post(self.url, {'status': 'IN_PROGRESS'},
                                    format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_advance_step(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, {'status': 'IN_PROGRESS'},
                                    format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.step.refresh_from_db()
        self.assertEqual(self.step.status, DiagnosticStep.Status.IN_PROGRESS)

    def test_invalid_transition_returns_400(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, {'status': 'DONE'},
                                    format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_response_shape_includes_status_and_timestamps(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, {'status': 'IN_PROGRESS'},
                                    format='json')
        data = response.data
        for key in ('id', 'flow_plan', 'visit', 'visit_code', 'sequence',
                    'step_type', 'label', 'department', 'status',
                    'expected_minutes', 'started_at', 'completed_at'):
            self.assertIn(key, data)
        self.assertEqual(data['status'], 'IN_PROGRESS')
        self.assertIsNotNone(data['started_at'])
        self.assertIsNone(data['completed_at'])
        self.assertEqual(data['visit_code'], self.visit.visit_code)


# ---------------------------------------------------------------------------
# Override helpers
# ---------------------------------------------------------------------------
def make_staff(username='override_officer', role=None):
    return User.objects.create_user(
        username=username, password='pass123',
        role=role or User.Role.FRONT_DESK,
    )


def make_classification(visit, lane, **kwargs):
    return ClassificationResult.objects.create(
        visit=visit, predicted_lane=lane, confidence=Decimal('0.8'),
        explanation={'rule': 'test_rule'}, **kwargs,
    )


def make_wait_estimate(visit, **kwargs):
    defaults = {
        'queue_wait_minutes': 5, 'service_minutes': 10, 'total_minutes': 15,
        'inputs': {'patients_ahead': 1},
    }
    defaults.update(kwargs)
    return WaitTimeEstimate.objects.create(visit=visit, **defaults)


# ============================================================
# StaffOverride model
# ============================================================

class StaffOverrideModelTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.lane = make_service_lane()
        self.visit = make_intake_visit(self.patient, 'Operational intake note')
        self.staff = make_staff()

    def make_override(self, **kwargs):
        defaults = {
            'visit': self.visit,
            'staff': self.staff,
            'override_type': StaffOverride.OverrideType.LANE_CLASSIFICATION,
            'decision_type': StaffOverride.DecisionType.OVERRIDE_RECOMMENDATION,
            'system_recommendation': {'service_lane_code': 'GENERAL_CONSULTATION'},
            'staff_decision': {'service_lane_id': self.lane.pk},
            'reason': 'Front-desk review indicates different routing.',
        }
        defaults.update(kwargs)
        return StaffOverride(**defaults)

    def test_can_create_valid_accept_decision(self):
        snapshot = {'service_lane_code': 'GENERAL_CONSULTATION'}
        override = self.make_override(
            decision_type=StaffOverride.DecisionType.ACCEPT_RECOMMENDATION,
            system_recommendation=snapshot,
            staff_decision=snapshot,
        )
        override.full_clean()
        override.save()
        self.assertFalse(override.applied)
        self.assertIsNone(override.applied_at)

    def test_can_create_valid_override_decision(self):
        override = self.make_override()
        override.full_clean()
        override.save()
        self.assertEqual(
            override.decision_type,
            StaffOverride.DecisionType.OVERRIDE_RECOMMENDATION,
        )

    def test_reason_cannot_be_blank(self):
        override = self.make_override(reason='   ')
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_system_recommendation_cannot_be_empty(self):
        override = self.make_override(system_recommendation={})
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_staff_decision_cannot_be_empty(self):
        override = self.make_override(staff_decision={})
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_override_must_differ_from_recommendation(self):
        snapshot = {'service_lane_id': self.lane.pk}
        override = self.make_override(
            system_recommendation=snapshot, staff_decision=dict(snapshot),
        )
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_applied_true_requires_applied_at(self):
        override = self.make_override(applied=True, applied_at=None)
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_applied_false_requires_applied_at_null(self):
        override = self.make_override(applied=False,
                                      applied_at=timezone.now())
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_related_classification_must_match_visit(self):
        other_visit = make_intake_visit(self.patient, 'Other note',
                                        visit_code='CFV-000099')
        classification = make_classification(other_visit, self.lane)
        override = self.make_override(related_classification=classification)
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_related_wait_estimate_must_match_visit(self):
        other_visit = make_intake_visit(self.patient, 'Other note',
                                        visit_code='CFV-000099')
        estimate = make_wait_estimate(other_visit)
        override = self.make_override(related_wait_estimate=estimate)
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_related_flow_plan_must_match_visit(self):
        other_visit = make_intake_visit(self.patient, 'Other note',
                                        visit_code='CFV-000099')
        plan = make_flow_plan(other_visit)
        override = self.make_override(related_flow_plan=plan)
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_related_step_must_match_visit(self):
        other_visit = make_intake_visit(self.patient, 'Other note',
                                        visit_code='CFV-000099')
        plan = make_flow_plan(other_visit)
        step = make_step(plan)
        override = self.make_override(related_step=step)
        with self.assertRaises(ValidationError):
            override.full_clean()

    def test_str_is_useful(self):
        override = self.make_override()
        override.save()
        text = str(override)
        self.assertIn(self.visit.visit_code, text)
        self.assertIn('LANE_CLASSIFICATION', text)
        self.assertIn('OVERRIDE_RECOMMENDATION', text)
        self.assertIn(self.staff.username, text)


# ============================================================
# OverrideService
# ============================================================

class OverrideServiceTests(TestCase):

    def setUp(self):
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        self.staff = make_staff()
        self.now = timezone.now()
        self.general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        self.follow_up = self.lanes[ServiceLane.Code.FOLLOW_UP_VISIT]
        self.visit = make_intake_visit(
            self.patient, 'Operational intake note',
            service_lane=self.general, department=self.dept,
        )

    def record(self, **kwargs):
        defaults = {
            'visit': self.visit,
            'staff': self.staff,
            'override_type': StaffOverride.OverrideType.LANE_CLASSIFICATION,
            'decision_type': StaffOverride.DecisionType.OVERRIDE_RECOMMENDATION,
            'system_recommendation': {'service_lane_code': self.general.code},
            'staff_decision': {'service_lane_id': self.follow_up.pk},
            'reason': 'Front-desk review indicates a follow-up visit.',
            'now': self.now,
        }
        defaults.update(kwargs)
        return OverrideService.record_decision(**defaults)

    def test_accept_recorded_with_mandatory_reason(self):
        snapshot = {'service_lane_code': self.general.code}
        override = self.record(
            decision_type=StaffOverride.DecisionType.ACCEPT_RECOMMENDATION,
            system_recommendation=snapshot,
            staff_decision=dict(snapshot),
        )
        self.assertTrue(override.applied)
        self.assertEqual(override.applied_at, self.now)
        self.visit.refresh_from_db()
        # Accepting confirms the recommendation without changing the visit.
        self.assertEqual(self.visit.service_lane, self.general)

    def test_blank_reason_rejected(self):
        with self.assertRaises(ValidationError):
            self.record(reason='   ')
        self.assertEqual(StaffOverride.objects.count(), 0)

    def test_override_recorded_and_applied(self):
        override = self.record()
        self.assertTrue(override.applied)
        self.assertEqual(override.applied_at, self.now)

    def test_apply_decision_false_records_without_changes(self):
        override = self.record(apply_decision=False)
        self.assertFalse(override.applied)
        self.assertIsNone(override.applied_at)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.service_lane, self.general)

    def test_lane_override_updates_service_lane(self):
        self.record()
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.service_lane, self.follow_up)

    def test_lane_override_updates_urgency_and_department(self):
        other_dept = make_department(code='OTHER_DEPT', name='Other')
        self.record(staff_decision={
            'service_lane_id': self.follow_up.pk,
            'urgency_hint': 'HIGH',
            'department_id': other_dept.pk,
        })
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.urgency_hint, PatientVisit.UrgencyHint.HIGH)
        self.assertEqual(self.visit.department, other_dept)

    def test_priority_override_updates_visit_score(self):
        self.record(
            override_type=StaffOverride.OverrideType.PRIORITY_SCORE,
            system_recommendation={'priority_score': 45},
            staff_decision={'priority_score': 88},
        )
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.priority_score, 88)

    def test_priority_override_updates_active_queue_entry(self):
        entry = QueueEntry.objects.create(visit=self.visit,
                                          department=self.dept)
        self.record(
            override_type=StaffOverride.OverrideType.PRIORITY_SCORE,
            system_recommendation={'priority_score': 45},
            staff_decision={'priority_score': 88},
        )
        entry.refresh_from_db()
        self.assertEqual(entry.priority_score, 88)

    def test_negative_priority_rejected(self):
        with self.assertRaises(ValidationError):
            self.record(
                override_type=StaffOverride.OverrideType.PRIORITY_SCORE,
                system_recommendation={'priority_score': 45},
                staff_decision={'priority_score': -5},
            )
        self.assertEqual(StaffOverride.objects.count(), 0)

    def test_wait_estimate_override_creates_manual_snapshot(self):
        self.record(
            override_type=StaffOverride.OverrideType.WAIT_TIME_ESTIMATE,
            system_recommendation={'total_minutes': 20},
            staff_decision={
                'queue_wait_minutes': 30,
                'service_minutes': 15,
                'total_minutes': 45,
            },
        )
        estimate = WaitTimeEstimate.objects.get(visit=self.visit)
        self.assertEqual(estimate.method,
                         WaitTimeEstimate.Method.MANUAL_OVERRIDE)
        self.assertEqual(estimate.total_minutes, 45)
        self.assertEqual(estimate.created_by, self.staff)
        self.assertEqual(estimate.inputs['source'], 'staff_override')

    def test_flow_plan_regenerate_override_creates_plan(self):
        self.record(
            override_type=StaffOverride.OverrideType.FLOW_PLAN,
            system_recommendation={'plan': 'none'},
            staff_decision={'regenerate': True},
        )
        plan = VisitFlowPlan.objects.get(visit=self.visit)
        self.assertEqual(plan.steps.count(), 2)
        self.assertEqual(plan.generated_by, self.staff)

    def test_flow_plan_without_regenerate_records_only(self):
        override = self.record(
            override_type=StaffOverride.OverrideType.FLOW_PLAN,
            system_recommendation={'plan': 'keep'},
            staff_decision={'regenerate': False},
        )
        self.assertTrue(override.applied)
        self.assertFalse(VisitFlowPlan.objects.filter(visit=self.visit).exists())

    def test_step_status_override_advances_step(self):
        plan = DiagnosticFlowService.generate_flow_plan(self.visit)
        step = plan.steps.first()
        self.record(
            override_type=StaffOverride.OverrideType.STEP_STATUS,
            system_recommendation={'status': 'PENDING'},
            staff_decision={'step_id': step.pk, 'status': 'IN_PROGRESS'},
        )
        step.refresh_from_db()
        self.assertEqual(step.status, DiagnosticStep.Status.IN_PROGRESS)

    def test_invalid_step_transition_rejected(self):
        plan = DiagnosticFlowService.generate_flow_plan(self.visit)
        step = plan.steps.first()
        with self.assertRaises(ValidationError):
            self.record(
                override_type=StaffOverride.OverrideType.STEP_STATUS,
                system_recommendation={'status': 'PENDING'},
                staff_decision={'step_id': step.pk, 'status': 'DONE'},
            )
        # The whole decision rolls back: no override row remains.
        self.assertEqual(StaffOverride.objects.count(), 0)

    def test_routing_override_updates_department_and_provider(self):
        other_dept = make_department(code='ROUTE_DEPT', name='Route Dept')
        provider = make_provider(other_dept, username='route_provider')
        self.record(
            override_type=StaffOverride.OverrideType.ROUTING,
            system_recommendation={'department_id': self.dept.pk},
            staff_decision={
                'department_id': other_dept.pk,
                'assigned_provider_id': provider.pk,
            },
        )
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.department, other_dept)
        self.assertEqual(self.visit.assigned_provider, provider)

    def test_routing_provider_department_mismatch_rejected(self):
        other_dept = make_department(code='ROUTE_DEPT', name='Route Dept')
        provider = make_provider(self.dept, username='mismatch_provider')
        with self.assertRaises(ValidationError):
            self.record(
                override_type=StaffOverride.OverrideType.ROUTING,
                system_recommendation={'department_id': self.dept.pk},
                staff_decision={
                    'department_id': other_dept.pk,
                    'assigned_provider_id': provider.pk,
                },
            )

    def test_unknown_staff_decision_key_rejected(self):
        with self.assertRaises(ValidationError):
            self.record(staff_decision={
                'service_lane_id': self.follow_up.pk,
                'bogus_key': 1,
            })

    def test_related_object_mismatch_rejected(self):
        other_visit = make_intake_visit(self.patient, 'Other note',
                                        visit_code='CFV-000099')
        classification = make_classification(other_visit, self.general)
        with self.assertRaises(ValidationError):
            self.record(related_classification=classification)

    def test_apply_override_rejects_already_applied(self):
        override = self.record()
        with self.assertRaises(ValidationError):
            OverrideService.apply_override(override, now=self.now)

    def test_record_then_apply_later(self):
        override = self.record(apply_decision=False)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.service_lane, self.general)
        OverrideService.apply_override(override, now=self.now)
        override.refresh_from_db()
        self.visit.refresh_from_db()
        self.assertTrue(override.applied)
        self.assertEqual(self.visit.service_lane, self.follow_up)

    def test_audit_logs_created(self):
        self.record()
        self.assertTrue(
            AuditLog.objects.filter(action='STAFF_OVERRIDE_RECORDED').exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(action='STAFF_OVERRIDE_APPLIED').exists()
        )


# ============================================================
# Staff override API
# ============================================================

class StaffOverrideAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        self.general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        self.follow_up = self.lanes[ServiceLane.Code.FOLLOW_UP_VISIT]
        self.visit = make_intake_visit(
            self.patient, 'Operational intake note',
            service_lane=self.general, department=self.dept,
        )
        self.url = reverse('api:visit_overrides', args=[self.visit.pk])
        self.staff = make_staff('api_override_nurse', role=User.Role.TRIAGE_NURSE)

    def lane_payload(self, **kwargs):
        payload = {
            'override_type': 'LANE_CLASSIFICATION',
            'decision_type': 'OVERRIDE_RECOMMENDATION',
            'system_recommendation': {'service_lane_code': self.general.code},
            'staff_decision': {'service_lane_id': self.follow_up.pk},
            'reason': 'Front-desk review indicates a follow-up visit.',
            'apply_decision': True,
        }
        payload.update(kwargs)
        return payload

    def test_anonymous_post_denied(self):
        response = self.client.post(self.url, self.lane_payload(),
                                    format='json')
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_provider_post_denied_for_lane_override(self):
        provider = make_staff('override_provider', role=User.Role.PROVIDER)
        self.client.force_authenticate(user=provider)
        response = self.client.post(self.url, self.lane_payload(),
                                    format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_create_override(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, self.lane_payload(),
                                    format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(StaffOverride.objects.count(), 1)

    def test_blank_reason_returns_400(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(
            self.url, self.lane_payload(reason='   '), format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_empty_system_recommendation_returns_400(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(
            self.url, self.lane_payload(system_recommendation={}),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_empty_staff_decision_returns_400(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(
            self.url, self.lane_payload(staff_decision={}), format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_lane_override_applies_visit_update(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, self.lane_payload(),
                                    format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.service_lane, self.follow_up)

    def test_priority_override_applies_priority_update(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, self.lane_payload(
            override_type='PRIORITY_SCORE',
            system_recommendation={'priority_score': 45},
            staff_decision={'priority_score': 77},
        ), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.visit.refresh_from_db()
        self.assertEqual(self.visit.priority_score, 77)

    def test_response_shape(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, self.lane_payload(),
                                    format='json')
        data = response.data
        for key in ('id', 'visit', 'visit_code', 'override_type',
                    'decision_type', 'system_recommendation', 'staff_decision',
                    'reason', 'applied', 'applied_at', 'staff', 'created_at'):
            self.assertIn(key, data)
        self.assertEqual(data['visit'], self.visit.pk)
        self.assertEqual(data['visit_code'], self.visit.visit_code)
        self.assertTrue(data['applied'])
        self.assertIsNotNone(data['applied_at'])
        self.assertEqual(data['staff']['id'], self.staff.pk)
        self.assertEqual(data['staff']['username'], self.staff.username)

    def test_related_object_mismatch_returns_400(self):
        other_visit = make_intake_visit(self.patient, 'Other note',
                                        visit_code='CFV-000099')
        classification = make_classification(other_visit, self.general)
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(self.url, self.lane_payload(
            related_classification=classification.pk,
        ), format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_history_returns_ordered_results(self):
        self.client.force_authenticate(user=self.staff)
        first = self.client.post(self.url, self.lane_payload(
            apply_decision=False,
        ), format='json')
        second = self.client.post(self.url, self.lane_payload(
            override_type='PRIORITY_SCORE',
            system_recommendation={'priority_score': 45},
            staff_decision={'priority_score': 60},
            apply_decision=False,
        ), format='json')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        result_ids = [item['id'] for item in response.data['results']]
        # Newest first.
        self.assertEqual(result_ids[0], second.data['id'])
        self.assertEqual(result_ids[1], first.data['id'])

    def test_get_anonymous_denied(self):
        response = self.client.get(self.url)
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )


# ============================================================
# Granular clinic API permissions
# ============================================================

class GranularPermissionBase(TestCase):
    """Shared setup and helpers for endpoint permission-matrix tests."""

    def setUp(self):
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        self.visit = make_intake_visit(
            self.patient, 'Came for a blood test today',
            service_lane=self.lanes[ServiceLane.Code.DIAGNOSTIC_TEST],
            department=self.dept,
        )
        self._user_counter = 0

    def client_for(self, role):
        self._user_counter += 1
        user = User.objects.create_user(
            username=f'perm_{role.lower()}_{self._user_counter}',
            password='pass123', role=role,
        )
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def assert_role_access(self, make_request, allowed, denied):
        for role in allowed:
            response = make_request(self.client_for(role))
            self.assertTrue(
                200 <= response.status_code < 300,
                msg=f'{role} should be allowed (got {response.status_code}).',
            )
        for role in denied:
            response = make_request(self.client_for(role))
            self.assertEqual(
                response.status_code, status.HTTP_403_FORBIDDEN,
                msg=f'{role} should be denied (got {response.status_code}).',
            )
        anon = make_request(APIClient())
        self.assertIn(
            anon.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )


class ClassifyPermissionTests(GranularPermissionBase):

    def test_matrix(self):
        url = reverse('api:classify_visit', args=[self.visit.pk])
        self.assert_role_access(
            lambda c: c.post(url, {}, format='json'),
            allowed=(User.Role.ADMIN, User.Role.FRONT_DESK, User.Role.TRIAGE_NURSE),
            denied=(User.Role.PROVIDER, User.Role.DIAGNOSTIC_STAFF),
        )


class QueuePermissionTests(GranularPermissionBase):

    def test_matrix(self):
        url = reverse('api:queue')
        self.assert_role_access(
            lambda c: c.get(url),
            allowed=(User.Role.ADMIN, User.Role.FRONT_DESK, User.Role.TRIAGE_NURSE,
                     User.Role.PROVIDER, User.Role.DIAGNOSTIC_STAFF),
            denied=(),
        )


class RecalculatePriorityPermissionTests(GranularPermissionBase):

    def test_matrix(self):
        url = reverse('api:recalculate_priority', args=[self.visit.pk])
        self.assert_role_access(
            lambda c: c.post(url, {}, format='json'),
            allowed=(User.Role.ADMIN, User.Role.TRIAGE_NURSE),
            denied=(User.Role.FRONT_DESK, User.Role.PROVIDER,
                    User.Role.DIAGNOSTIC_STAFF),
        )


class WaitEstimatePermissionTests(GranularPermissionBase):

    def test_matrix(self):
        url = reverse('api:wait_estimate', args=[self.visit.pk])
        self.assert_role_access(
            lambda c: c.post(url, {}, format='json'),
            allowed=(User.Role.ADMIN, User.Role.FRONT_DESK,
                     User.Role.TRIAGE_NURSE, User.Role.DIAGNOSTIC_STAFF),
            denied=(User.Role.PROVIDER,),
        )


class FlowPlanPermissionTests(GranularPermissionBase):

    def test_matrix(self):
        url = reverse('api:flow_plan', args=[self.visit.pk])
        self.assert_role_access(
            lambda c: c.post(url, {}, format='json'),
            allowed=(User.Role.ADMIN, User.Role.TRIAGE_NURSE,
                     User.Role.DIAGNOSTIC_STAFF),
            denied=(User.Role.FRONT_DESK, User.Role.PROVIDER),
        )


class StepAdvancePermissionTests(GranularPermissionBase):

    def setUp(self):
        super().setUp()
        self.plan = DiagnosticFlowService.generate_flow_plan(self.visit)
        self.reg_step = self.plan.steps.get(
            step_type=DiagnosticStep.StepType.REGISTRATION)
        self.review_step = self.plan.steps.get(
            step_type=DiagnosticStep.StepType.DOCTOR_REVIEW)

    def advance(self, client, step, new_status='IN_PROGRESS'):
        url = reverse('api:advance_step', args=[step.pk])
        return client.post(url, {'status': new_status}, format='json')

    def test_admin_can_advance_diagnostic_step(self):
        response = self.advance(self.client_for(User.Role.ADMIN), self.reg_step)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_admin_can_advance_provider_step(self):
        response = self.advance(self.client_for(User.Role.ADMIN), self.review_step)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_provider_allowed_for_provider_step(self):
        response = self.advance(self.client_for(User.Role.PROVIDER), self.review_step)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_provider_denied_for_diagnostic_step(self):
        response = self.advance(self.client_for(User.Role.PROVIDER), self.reg_step)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_diagnostic_staff_allowed_for_diagnostic_step(self):
        response = self.advance(
            self.client_for(User.Role.DIAGNOSTIC_STAFF), self.reg_step)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_diagnostic_staff_denied_for_provider_step(self):
        response = self.advance(
            self.client_for(User.Role.DIAGNOSTIC_STAFF), self.review_step)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_front_desk_denied(self):
        response = self.advance(self.client_for(User.Role.FRONT_DESK), self.reg_step)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_triage_nurse_denied(self):
        response = self.advance(self.client_for(User.Role.TRIAGE_NURSE), self.reg_step)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_denied(self):
        response = self.advance(APIClient(), self.reg_step)
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_provider_denied_when_step_assigned_to_other_provider(self):
        dept = make_department(code='OWND', name='Owner Dept')
        owning_user = make_provider_user('owning_provider_a')
        owning_provider = Provider.objects.create(user=owning_user, department=dept)
        visit = make_intake_visit(
            self.patient, 'Emergency severe bleeding case', visit_code='CFV-000300',
            service_lane=self.lanes[ServiceLane.Code.EMERGENCY_ATTENTION],
            department=dept, assigned_provider=owning_provider,
        )
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        emergency_step = plan.steps.get(
            step_type=DiagnosticStep.StepType.EMERGENCY_DESK)
        # A different provider user is denied by the ownership rule.
        response = self.advance(self.client_for(User.Role.PROVIDER), emergency_step)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_provider_allowed_when_step_assigned_to_self(self):
        dept = make_department(code='SELFD', name='Self Dept')
        owning_user = make_provider_user('owning_provider_b')
        owning_provider = Provider.objects.create(user=owning_user, department=dept)
        visit = make_intake_visit(
            self.patient, 'Emergency severe bleeding case', visit_code='CFV-000301',
            service_lane=self.lanes[ServiceLane.Code.EMERGENCY_ATTENTION],
            department=dept, assigned_provider=owning_provider,
        )
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        emergency_step = plan.steps.get(
            step_type=DiagnosticStep.StepType.EMERGENCY_DESK)
        client = APIClient()
        client.force_authenticate(owning_user)
        response = self.advance(client, emergency_step)
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class OverrideCreatePermissionTests(GranularPermissionBase):

    def setUp(self):
        super().setUp()
        self.plan = DiagnosticFlowService.generate_flow_plan(self.visit)
        self.reg_step = self.plan.steps.get(
            step_type=DiagnosticStep.StepType.REGISTRATION)
        self.review_step = self.plan.steps.get(
            step_type=DiagnosticStep.StepType.DOCTOR_REVIEW)
        self.other_lane = self.lanes[ServiceLane.Code.FOLLOW_UP_VISIT]
        self.url = reverse('api:visit_overrides', args=[self.visit.pk])

    def payload(self, override_type, staff_decision=None):
        decisions = {
            StaffOverride.OverrideType.LANE_CLASSIFICATION:
                {'service_lane_id': self.other_lane.pk},
            StaffOverride.OverrideType.PRIORITY_SCORE: {'priority_score': 55},
            StaffOverride.OverrideType.WAIT_TIME_ESTIMATE:
                {'queue_wait_minutes': 5, 'service_minutes': 10, 'total_minutes': 15},
            StaffOverride.OverrideType.FLOW_PLAN: {'regenerate': False},
            StaffOverride.OverrideType.ROUTING: {'department_id': self.dept.pk},
        }
        return {
            'override_type': override_type,
            'decision_type': 'OVERRIDE_RECOMMENDATION',
            'system_recommendation': {'source': 'system'},
            'staff_decision': (staff_decision if staff_decision is not None
                               else decisions[override_type]),
            'reason': 'Operational review by staff.',
            'apply_decision': False,
        }

    def step_payload(self, step):
        return self.payload(
            StaffOverride.OverrideType.STEP_STATUS,
            staff_decision={'step_id': step.pk, 'status': 'IN_PROGRESS'},
        )

    def test_non_step_override_type_role_matrix(self):
        OT = StaffOverride.OverrideType
        matrix = {
            OT.LANE_CLASSIFICATION: {User.Role.ADMIN, User.Role.TRIAGE_NURSE},
            OT.PRIORITY_SCORE: {User.Role.ADMIN, User.Role.TRIAGE_NURSE},
            OT.WAIT_TIME_ESTIMATE: {User.Role.ADMIN, User.Role.FRONT_DESK,
                                    User.Role.TRIAGE_NURSE, User.Role.DIAGNOSTIC_STAFF},
            OT.FLOW_PLAN: {User.Role.ADMIN, User.Role.TRIAGE_NURSE,
                           User.Role.PROVIDER, User.Role.DIAGNOSTIC_STAFF},
            OT.ROUTING: {User.Role.ADMIN, User.Role.TRIAGE_NURSE},
        }
        clinic_roles = (User.Role.ADMIN, User.Role.FRONT_DESK,
                        User.Role.TRIAGE_NURSE, User.Role.PROVIDER,
                        User.Role.DIAGNOSTIC_STAFF)
        for override_type, allowed in matrix.items():
            for role in clinic_roles:
                with self.subTest(override_type=override_type, role=role):
                    response = self.client_for(role).post(
                        self.url, self.payload(override_type), format='json')
                    if role in allowed:
                        self.assertNotEqual(response.status_code,
                                            status.HTTP_403_FORBIDDEN)
                        self.assertLess(response.status_code, 300)
                    else:
                        self.assertEqual(response.status_code,
                                         status.HTTP_403_FORBIDDEN)
            with self.subTest(override_type=override_type, actor='anonymous'):
                self.assertIn(
                    APIClient().post(
                        self.url, self.payload(override_type), format='json'
                    ).status_code,
                    (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_step_status_coarse_role_gate(self):
        payload = self.step_payload(self.reg_step)
        for role in (User.Role.FRONT_DESK, User.Role.TRIAGE_NURSE):
            with self.subTest(role=role):
                self.assertEqual(
                    self.client_for(role).post(
                        self.url, payload, format='json').status_code,
                    status.HTTP_403_FORBIDDEN)
        self.assertIn(
            APIClient().post(self.url, payload, format='json').status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_provider_can_override_provider_step(self):
        response = self.client_for(User.Role.PROVIDER).post(
            self.url, self.step_payload(self.review_step), format='json')
        self.assertNotEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertLess(response.status_code, 300)

    def test_provider_cannot_override_diagnostic_step(self):
        response = self.client_for(User.Role.PROVIDER).post(
            self.url, self.step_payload(self.reg_step), format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_diagnostic_staff_can_override_diagnostic_step(self):
        response = self.client_for(User.Role.DIAGNOSTIC_STAFF).post(
            self.url, self.step_payload(self.reg_step), format='json')
        self.assertNotEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertLess(response.status_code, 300)

    def test_diagnostic_staff_cannot_override_provider_step(self):
        response = self.client_for(User.Role.DIAGNOSTIC_STAFF).post(
            self.url, self.step_payload(self.review_step), format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_override_any_step(self):
        for step in (self.reg_step, self.review_step):
            response = self.client_for(User.Role.ADMIN).post(
                self.url, self.step_payload(step), format='json')
            self.assertNotEqual(response.status_code, status.HTTP_403_FORBIDDEN)
            self.assertLess(response.status_code, 300)


class OverrideHistoryPermissionTests(GranularPermissionBase):

    def test_matrix(self):
        url = reverse('api:visit_overrides', args=[self.visit.pk])
        self.assert_role_access(
            lambda c: c.get(url),
            allowed=(User.Role.ADMIN, User.Role.FRONT_DESK, User.Role.TRIAGE_NURSE,
                     User.Role.PROVIDER, User.Role.DIAGNOSTIC_STAFF),
            denied=(),
        )


# ============================================================
# Visit list / create / detail / mark-waiting / step-list API
# ============================================================

class VisitListAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.other_patient = Patient.objects.create(
            patient_code='CFP-000099', full_name='Other Patient', age=41,
        )
        self.lanes = make_all_lanes()
        self.dept_a = make_department(code='DEPT_A', name='Alpha')
        self.dept_b = make_department(code='DEPT_B', name='Bravo')
        self.visit_a = make_intake_visit(
            self.patient, 'Operational intake note', visit_code='CFV-000001',
            service_lane=self.lanes[ServiceLane.Code.GENERAL_CONSULTATION],
            department=self.dept_a, status=PatientVisit.Status.WAITING,
        )
        self.visit_b = make_intake_visit(
            self.other_patient, 'Severe bleeding reported',
            visit_code='CFV-000002',
            service_lane=self.lanes[ServiceLane.Code.EMERGENCY_ATTENTION],
            department=self.dept_b,
        )
        self.url = reverse('api:visits')
        self.staff = make_staff('visit_list_staff')
        self.client.force_authenticate(user=self.staff)

    def test_list_returns_paginated_rows(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        row = response.data['results'][0]
        for key in ('id', 'visit_code', 'patient', 'status', 'visit_type',
                    'urgency_hint', 'risk_flag', 'priority_score',
                    'service_lane', 'department', 'arrival_time'):
            self.assertIn(key, row)
        self.assertIn('patient_code', row['patient'])

    def test_filter_by_status(self):
        response = self.client.get(self.url, {'status': 'WAITING'})
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['visit_code'],
                         'CFV-000001')

    def test_invalid_status_returns_400(self):
        response = self.client.get(self.url, {'status': 'NOT_A_STATUS'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filter_by_department_code(self):
        response = self.client.get(self.url, {'department': 'DEPT_B'})
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['visit_code'],
                         'CFV-000002')

    def test_filter_by_service_lane_pk(self):
        lane = self.lanes[ServiceLane.Code.EMERGENCY_ATTENTION]
        response = self.client.get(self.url, {'service_lane': lane.pk})
        self.assertEqual(response.data['count'], 1)

    def test_filter_by_patient(self):
        response = self.client.get(self.url, {'patient': self.patient.pk})
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['patient']['id'],
                         self.patient.pk)

    def test_anonymous_denied(self):
        response = APIClient().get(self.url)
        self.assertIn(response.status_code,
                      (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))


class VisitCreateAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.dept = make_department()
        self.lanes = make_all_lanes()
        self.general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        self.general.default_department = self.dept
        self.general.save()
        self.url = reverse('api:visits')
        self.front_desk = make_staff('visit_create_fd')

    def payload(self, **overrides):
        payload = {
            'patient': self.patient.pk,
            'visit_type': 'WALK_IN',
            'chief_complaint_text': 'General consultation for routine concern',
            'service_lane': self.general.pk,
        }
        payload.update(overrides)
        return payload

    def test_front_desk_can_create_visit(self):
        self.client.force_authenticate(user=self.front_desk)
        response = self.client.post(self.url, self.payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['visit_code'].startswith('CFV-'))
        # Department resolved from the lane's default department.
        self.assertEqual(response.data['department']['code'], self.dept.code)
        # Aggregate keys present and empty on a fresh visit.
        self.assertIsNone(response.data['classification'])
        self.assertIsNone(response.data['queue_entry'])
        self.assertEqual(response.data['overrides'], [])
        visit = PatientVisit.objects.get(pk=response.data['id'])
        self.assertEqual(visit.created_by, self.front_desk)

    def test_admin_can_create_visit(self):
        admin = make_staff('visit_create_admin', role=User.Role.ADMIN)
        self.client.force_authenticate(user=admin)
        response = self.client.post(self.url, self.payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_other_clinic_roles_cannot_create(self):
        for index, role in enumerate((User.Role.TRIAGE_NURSE,
                                      User.Role.PROVIDER,
                                      User.Role.DIAGNOSTIC_STAFF)):
            user = make_staff(f'visit_create_denied_{index}', role=role)
            self.client.force_authenticate(user=user)
            response = self.client.post(self.url, self.payload(),
                                        format='json')
            self.assertEqual(response.status_code,
                             status.HTTP_403_FORBIDDEN,
                             msg=f'{role} should not create visits.')

    def test_anonymous_denied(self):
        response = APIClient().post(self.url, self.payload(), format='json')
        self.assertIn(response.status_code,
                      (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_blank_complaint_returns_400(self):
        self.client.force_authenticate(user=self.front_desk)
        response = self.client.post(
            self.url, self.payload(chief_complaint_text='   '), format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unknown_patient_returns_400(self):
        self.client.force_authenticate(user=self.front_desk)
        response = self.client.post(self.url, self.payload(patient=99999),
                                    format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class VisitDetailAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        general = self.lanes[ServiceLane.Code.GENERAL_CONSULTATION]
        general.default_department = self.dept
        general.save()
        self.staff = make_staff('visit_detail_staff')
        self.client.force_authenticate(user=self.staff)

    def test_bare_visit_returns_null_workflow_state(self):
        visit = make_intake_visit(self.patient, 'Operational intake note')
        response = self.client.get(reverse('api:visit_detail',
                                           args=[visit.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data['classification'])
        self.assertIsNone(response.data['queue_entry'])
        self.assertIsNone(response.data['wait_estimate'])
        self.assertIsNone(response.data['flow_plan'])
        self.assertEqual(response.data['overrides'], [])

    def test_exercised_visit_returns_full_aggregate(self):
        visit = make_intake_visit(
            self.patient, 'General consultation for routine concern')
        ClassificationService.classify_visit(visit)
        visit.refresh_from_db()
        VisitService.mark_visit_waiting(visit=visit)
        WaitTimeService.estimate_wait_time(visit)
        DiagnosticFlowService.generate_flow_plan(visit)
        OverrideService.record_decision(
            visit=visit, staff=self.staff,
            override_type=StaffOverride.OverrideType.PRIORITY_SCORE,
            decision_type=StaffOverride.DecisionType.OVERRIDE_RECOMMENDATION,
            system_recommendation={'priority_score': visit.priority_score},
            staff_decision={'priority_score': visit.priority_score + 10},
            reason='Front-desk reported worsening condition.',
        )

        response = self.client.get(reverse('api:visit_detail',
                                           args=[visit.pk]))
        data = response.data
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(data['classification']['predicted_lane']['code'],
                         ServiceLane.Code.GENERAL_CONSULTATION)
        self.assertEqual(data['queue_entry']['state'], 'QUEUED')
        self.assertIn('total_minutes', data['wait_estimate'])
        self.assertEqual(len(data['flow_plan']['steps']), 2)
        self.assertEqual(len(data['overrides']), 1)
        self.assertIn('chief_complaint_text', data)

    def test_unknown_visit_returns_404(self):
        response = self.client.get(reverse('api:visit_detail', args=[99999]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class MarkWaitingAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.dept = make_department()
        self.visit = make_intake_visit(
            self.patient, 'Operational intake note', department=self.dept,
        )
        self.url = reverse('api:mark_visit_waiting', args=[self.visit.pk])
        self.nurse = make_staff('mark_waiting_nurse',
                                role=User.Role.TRIAGE_NURSE)

    def test_triage_nurse_can_mark_waiting(self):
        self.client.force_authenticate(user=self.nurse)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['visit']['status'], 'WAITING')
        self.assertEqual(response.data['queue_entry']['department']['code'],
                         self.dept.code)
        self.assertTrue(QueueEntry.objects.filter(
            visit=self.visit, state=QueueEntry.State.QUEUED).exists())

    def test_front_desk_allowed(self):
        front_desk = make_staff('mark_waiting_fd')
        self.client.force_authenticate(user=front_desk)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_duplicate_active_entry_returns_400(self):
        self.client.force_authenticate(user=self.nurse)
        self.client.post(self.url, {}, format='json')
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_department_returns_400(self):
        bare_visit = make_intake_visit(
            self.patient, 'Operational intake note', visit_code='CFV-000050',
        )
        self.client.force_authenticate(user=self.nurse)
        response = self.client.post(
            reverse('api:mark_visit_waiting', args=[bare_visit.pk]),
            {}, format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_provider_and_diagnostic_staff_denied(self):
        for index, role in enumerate((User.Role.PROVIDER,
                                      User.Role.DIAGNOSTIC_STAFF)):
            user = make_staff(f'mark_waiting_denied_{index}', role=role)
            self.client.force_authenticate(user=user)
            response = self.client.post(self.url, {}, format='json')
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_denied(self):
        response = APIClient().post(self.url, {}, format='json')
        self.assertIn(response.status_code,
                      (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))


class DiagnosticStepListAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.patient = make_patient()
        self.lanes = make_all_lanes()
        self.dept = make_department()
        self.visit = make_intake_visit(
            self.patient, 'Blood test and sample collection',
            service_lane=self.lanes[ServiceLane.Code.DIAGNOSTIC_TEST],
            department=self.dept,
        )
        self.plan = DiagnosticFlowService.generate_flow_plan(self.visit)
        self.url = reverse('api:diagnostic_steps')
        self.staff = make_staff('step_list_staff')
        self.client.force_authenticate(user=self.staff)

    def test_list_returns_ordered_steps(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 5)
        sequences = [row['sequence'] for row in response.data['results']]
        self.assertEqual(sequences, sorted(sequences))
        self.assertEqual(response.data['results'][0]['visit_code'],
                         self.visit.visit_code)

    def test_filter_by_status(self):
        step = self.plan.steps.first()
        DiagnosticFlowService.advance_step(
            step, DiagnosticStep.Status.IN_PROGRESS)
        response = self.client.get(self.url, {'status': 'IN_PROGRESS'})
        self.assertEqual(response.data['count'], 1)
        response = self.client.get(self.url, {'status': 'PENDING'})
        self.assertEqual(response.data['count'], 4)

    def test_invalid_status_returns_400(self):
        response = self.client.get(self.url, {'status': 'NOT_A_STATUS'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filter_by_department_code(self):
        # Only department-bound step types carry the visit department.
        response = self.client.get(self.url, {'department': self.dept.code})
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['step_type'],
                         'DOCTOR_REVIEW')

    def test_anonymous_denied(self):
        response = APIClient().get(self.url)
        self.assertIn(response.status_code,
                      (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))


# ============================================================
# Migration state
# ============================================================

class MigrationStateTests(TestCase):

    def test_no_missing_visits_migrations(self):
        out = StringIO()
        try:
            call_command(
                'makemigrations', 'visits',
                check=True, dry_run=True, stdout=out, stderr=out,
            )
        except SystemExit as exc:
            if exc.code not in (0, None):
                self.fail('visits has missing migrations:\n' + out.getvalue())
