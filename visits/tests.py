from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from catalog.models import Department, Provider, ServiceLane
from patients.models import Patient
from visits.models import PatientVisit, QueueEntry
from visits.services import VisitService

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
