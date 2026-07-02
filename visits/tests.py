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
from visits.models import ClassificationResult, PatientVisit, QueueEntry
from visits.services import ClassificationService, VisitService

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


def make_intake_visit(patient, text, visit_code='CFV-000001', **kwargs):
    """Create a visit with the given intake text for classification tests."""
    return PatientVisit.objects.create(
        visit_code=visit_code, patient=patient,
        visit_type=PatientVisit.VisitType.WALK_IN,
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
