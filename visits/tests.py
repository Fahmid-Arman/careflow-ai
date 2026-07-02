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
    ClassificationResult, PatientVisit, QueueEntry, WaitTimeEstimate,
)
from visits.services import (
    ClassificationService, PriorityQueueService, VisitService, WaitTimeService,
)

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def make_advisor(username):
    return User.objects.create_user(username=username, password='pass123',
                                    role=User.Role.ADVISOR)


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
    return Provider.objects.create(user=make_advisor(username),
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

    def test_student_user_is_denied(self):
        student = User.objects.create_user(
            username='cls_student', password='pass123', role=User.Role.STUDENT,
        )
        self.client.force_authenticate(user=student)
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_like_roles_can_classify(self):
        for role in (User.Role.SUPPORT_OFFICER, User.Role.ADVISOR,
                     User.Role.REVIEWER, User.Role.ADMIN):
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
        advisor = User.objects.create_user(
            username='cls_advisor_shape', password='pass123',
            role=User.Role.ADVISOR,
        )
        self.client.force_authenticate(user=advisor)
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
            username='cls_officer_upd', password='pass123',
            role=User.Role.SUPPORT_OFFICER,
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

    def staff_login(self, username='queue_advisor', role=None):
        user = User.objects.create_user(
            username=username, password='pass123',
            role=role or User.Role.ADVISOR,
        )
        self.client.force_authenticate(user=user)
        return user

    def test_anonymous_denied(self):
        response = self.client.get(self.url)
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_student_denied(self):
        self.staff_login('queue_student', role=User.Role.STUDENT)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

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
            username='recalc_officer', password='pass123',
            role=User.Role.SUPPORT_OFFICER,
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
            username='wait_advisor', password='pass123',
            role=User.Role.ADVISOR,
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
