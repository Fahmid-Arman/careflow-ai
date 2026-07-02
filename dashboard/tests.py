import json
from datetime import datetime, time, timedelta

from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User
from cases.models import SupportRequest, CaseAssignment
from appointments.models import Appointment
from accommodations.models import AccommodationRequest
from audit.utils import log_action

from catalog.models import Department, ServiceLane
from dashboard.services import DashboardStatsService
from patients.models import Patient
from visits.models import (
    ClassificationResult, DiagnosticStep, PatientVisit, QueueEntry,
    StaffOverride, VisitFlowPlan, WaitTimeEstimate,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def make_user(username, role, password='pass123'):
    return User.objects.create_user(username=username, password=password, role=role)


def make_support_request(student, status='PENDING'):
    return SupportRequest.objects.create(
        student=student,
        subject='Test request',
        request_type='ACADEMIC',
        description='Test description.',
        status=status,
    )


def make_case_assignment(support_request, advisor, officer):
    return CaseAssignment.objects.create(
        support_request=support_request,
        assigned_to=advisor,
        assigned_by=officer,
    )


def make_accommodation_request(student, status='SUBMITTED'):
    return AccommodationRequest.objects.create(
        student=student,
        accommodation_type='EXAM_SUPPORT',
        reason='Test reason',
        supporting_info='Test supporting info.',
        status=status,
    )


# ============================================================
# Student Dashboard Tests
# ============================================================

class StudentDashboardTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('sd_student',  User.Role.STUDENT)
        self.student2 = make_user('sd_student2', User.Role.STUDENT)
        self.advisor  = make_user('sd_advisor',  User.Role.ADVISOR)
        self.url      = reverse('dashboard:student_dashboard')

    def test_student_can_access_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/student_dashboard.html')

    def test_student_sees_own_support_request_count(self):
        make_support_request(self.student)
        make_support_request(self.student2)  # should not be counted
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.context['my_support_requests_count'], 1)

    def test_student_sees_own_accommodation_request_count(self):
        make_accommodation_request(self.student)
        make_accommodation_request(self.student2)  # should not be counted
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.context['my_accommodation_requests_count'], 1)

    def test_student_does_not_count_other_students_data(self):
        make_support_request(self.student2)
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.context['my_support_requests_count'], 0)

    def test_non_student_cannot_access_student_dashboard(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_student_sees_incomplete_profile_warning_if_no_profile(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertFalse(response.context['has_student_profile'])

    def test_student_does_not_see_profile_warning_after_creating_profile(self):
        from students.models import StudentProfile
        StudentProfile.objects.create(
            user=self.student,
            student_id='999999',
            department='Test Dept',
            year_of_study=1
        )
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertTrue(response.context['has_student_profile'])


# ============================================================
# Officer Dashboard Tests
# ============================================================

class OfficerDashboardTests(TestCase):

    def setUp(self):
        self.client  = Client()
        self.officer = make_user('od_officer', User.Role.SUPPORT_OFFICER)
        self.student = make_user('od_student', User.Role.STUDENT)
        self.advisor = make_user('od_advisor', User.Role.ADVISOR)
        self.url     = reverse('dashboard:officer_dashboard')

    def test_support_officer_can_access_dashboard(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/officer_dashboard.html')

    def test_officer_sees_pending_count(self):
        make_support_request(self.student, status='PENDING')
        make_support_request(self.student, status='IN_PROGRESS')
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.context['pending_support_requests_count'], 1)
        self.assertEqual(response.context['in_progress_support_requests_count'], 1)

    def test_officer_receives_recent_support_requests(self):
        make_support_request(self.student)
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertIn('recent_support_requests', response.context)
        self.assertEqual(len(response.context['recent_support_requests']), 1)

    def test_student_cannot_access_officer_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Advisor Dashboard Tests
# ============================================================

class AdvisorDashboardTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.advisor  = make_user('advd_advisor',  User.Role.ADVISOR)
        self.advisor2 = make_user('advd_advisor2', User.Role.ADVISOR)
        self.student  = make_user('advd_student',  User.Role.STUDENT)
        self.officer  = make_user('advd_officer',  User.Role.SUPPORT_OFFICER)
        self.url      = reverse('dashboard:advisor_dashboard')

    def test_advisor_can_access_dashboard(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/advisor_dashboard.html')

    def test_advisor_sees_own_assigned_case_count(self):
        sr = make_support_request(self.student)
        make_case_assignment(sr, self.advisor, self.officer)
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.context['my_assigned_cases_count'], 1)

    def test_advisor_does_not_see_other_advisors_cases(self):
        sr  = make_support_request(self.student)
        sr2 = make_support_request(self.student)
        make_case_assignment(sr,  self.advisor,  self.officer)
        make_case_assignment(sr2, self.advisor2, self.officer)
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.context['my_assigned_cases_count'], 1)

    def test_advisor_receives_recent_assigned_cases(self):
        sr = make_support_request(self.student)
        make_case_assignment(sr, self.advisor, self.officer)
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertIn('recent_assigned_cases', response.context)
        self.assertEqual(len(response.context['recent_assigned_cases']), 1)

    def test_student_cannot_access_advisor_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Reviewer Dashboard Tests
# ============================================================

class ReviewerDashboardTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.reviewer = make_user('rd_reviewer', User.Role.REVIEWER)
        self.student  = make_user('rd_student',  User.Role.STUDENT)
        self.url      = reverse('dashboard:reviewer_dashboard')

    def test_reviewer_can_access_dashboard(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/reviewer_dashboard.html')

    def test_reviewer_sees_submitted_accommodation_count(self):
        make_accommodation_request(self.student, status='SUBMITTED')
        make_accommodation_request(self.student, status='APPROVED')
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.context['submitted_accommodations_count'], 1)
        self.assertEqual(response.context['approved_accommodations_count'], 1)

    def test_reviewer_receives_recent_accommodations(self):
        make_accommodation_request(self.student)
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertIn('recent_accommodations', response.context)
        self.assertEqual(len(response.context['recent_accommodations']), 1)

    def test_student_cannot_access_reviewer_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Admin Dashboard Tests
# ============================================================

class AdminDashboardTests(TestCase):

    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('amd_admin',   User.Role.ADMIN)
        self.student = make_user('amd_student', User.Role.STUDENT)
        self.url     = reverse('dashboard:admin_dashboard')

    def test_admin_can_access_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/admin_dashboard.html')

    def test_admin_sees_total_users_count(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        # At minimum: admin + student created in setUp
        self.assertGreaterEqual(response.context['total_users_count'], 2)

    def test_admin_sees_total_support_requests_count(self):
        make_support_request(self.student)
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.context['total_support_requests_count'], 1)

    def test_admin_sees_recent_audit_logs(self):
        log_action(actor=self.admin, action='TEST_ACTION', description='Test.')
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertIn('recent_audit_logs', response.context)
        self.assertGreaterEqual(len(response.context['recent_audit_logs']), 1)

    def test_student_cannot_access_admin_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Demo Data Command Tests
# ============================================================

from django.core.management import call_command
from students.models import StudentProfile
from accommodations.models import ApprovalRecord
from audit.models import AuditLog

class DemoDataCommandTests(TestCase):
    def test_seed_demo_data_command(self):
        # Initial run
        call_command('seed_demo_data')

        # Verify users
        self.assertTrue(User.objects.filter(username='student_demo', role=User.Role.STUDENT).exists())
        self.assertTrue(User.objects.filter(username='officer_demo', role=User.Role.SUPPORT_OFFICER).exists())
        self.assertTrue(User.objects.filter(username='advisor_demo', role=User.Role.ADVISOR).exists())
        self.assertTrue(User.objects.filter(username='reviewer_demo', role=User.Role.REVIEWER).exists())
        self.assertTrue(User.objects.filter(username='admin_demo', role=User.Role.ADMIN).exists())

        # Verify data
        student = User.objects.get(username='student_demo')
        self.assertTrue(StudentProfile.objects.filter(user=student).exists())
        self.assertGreaterEqual(SupportRequest.objects.filter(student=student).count(), 1)
        self.assertGreaterEqual(CaseAssignment.objects.count(), 1)
        self.assertGreaterEqual(Appointment.objects.count(), 1)
        self.assertGreaterEqual(AccommodationRequest.objects.filter(student=student).count(), 1)
        self.assertGreaterEqual(ApprovalRecord.objects.count(), 1)
        self.assertGreaterEqual(AuditLog.objects.filter(action='DEMO_DATA_CREATED').count(), 1)

        # Ensure idempotency (running twice shouldn't crash or duplicate significantly)
        users_count_before = User.objects.count()
        call_command('seed_demo_data')
        self.assertEqual(User.objects.count(), users_count_before)


# ============================================================
# Home Redirect View Tests
# ============================================================
class HomeRedirectViewTests(TestCase):
    
    def setUp(self):
        self.client = Client()
        self.url = reverse('home')
        
    def test_unauthenticated_user_redirects_to_login(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse('accounts:login'))
        
    def test_student_redirects_to_student_dashboard(self):
        user = make_user('home_student', User.Role.STUDENT)
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse('dashboard:student_dashboard'))
        
    def test_officer_redirects_to_officer_dashboard(self):
        user = make_user('home_officer', User.Role.SUPPORT_OFFICER)
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse('dashboard:officer_dashboard'))
        
    def test_advisor_redirects_to_advisor_dashboard(self):
        user = make_user('home_advisor', User.Role.ADVISOR)
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse('dashboard:advisor_dashboard'))
        
    def test_reviewer_redirects_to_reviewer_dashboard(self):
        user = make_user('home_reviewer', User.Role.REVIEWER)
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse('dashboard:reviewer_dashboard'))
        
    def test_admin_redirects_to_admin_dashboard(self):
        user = make_user('home_admin', User.Role.ADMIN)
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertRedirects(response, reverse('dashboard:admin_dashboard'))


# ===========================================================================
# CareFlow AI dashboard KPI service and API
# ===========================================================================

CLINIC_TZ = timezone.get_current_timezone()


def _aware(date, hour=12):
    return timezone.make_aware(datetime.combine(date, time(hour, 0)), CLINIC_TZ)


def _make_lane(code, name, base_priority=45, base_service_minutes=10):
    return ServiceLane.objects.create(
        code=code, name=name, base_priority=base_priority,
        base_service_minutes=base_service_minutes,
    )


def _make_department(code, name, parallel_capacity=1):
    return Department.objects.create(
        code=code, name=name, parallel_capacity=parallel_capacity,
    )


def _make_visit(patient, code, arrival, status=PatientVisit.Status.REGISTERED,
                service_lane=None, department=None, priority_score=0, **kwargs):
    return PatientVisit.objects.create(
        visit_code=code, patient=patient,
        visit_type=PatientVisit.VisitType.WALK_IN,
        chief_complaint_text='operational intake note',
        arrival_time=arrival, status=status, service_lane=service_lane,
        department=department, priority_score=priority_score, **kwargs,
    )


def _make_estimate(visit, created, queue_wait, service, total):
    estimate = WaitTimeEstimate.objects.create(
        visit=visit, queue_wait_minutes=queue_wait, service_minutes=service,
        total_minutes=total, method=WaitTimeEstimate.Method.DETERMINISTIC_V1,
        inputs={'source': 'test'},
    )
    WaitTimeEstimate.objects.filter(pk=estimate.pk).update(created_at=created)
    return estimate


def _make_override(staff, created, decision_type, override_type, applied, visit):
    override = StaffOverride.objects.create(
        visit=visit, staff=staff, override_type=override_type,
        decision_type=decision_type,
        system_recommendation={'source': 'system'},
        staff_decision={'source': 'staff'},
        reason='operational review',
        applied=applied,
        applied_at=created if applied else None,
    )
    StaffOverride.objects.filter(pk=override.pk).update(created_at=created)
    return override


class DashboardStatsEmptyDayTests(TestCase):

    def test_empty_returns_zero_safe_structure(self):
        stats = DashboardStatsService.get_today_stats()
        summary = stats['summary']
        for key in ('visits_today', 'active_visits', 'waiting_visits',
                    'in_service_visits', 'completed_visits', 'cancelled_visits',
                    'active_queue_entries', 'emergency_waiting',
                    'average_estimated_wait_minutes',
                    'average_total_estimated_minutes', 'override_rate_percent'):
            self.assertEqual(summary[key], 0)
        self.assertEqual(stats['by_service_lane'], [])
        self.assertEqual(stats['by_department'], [])
        self.assertEqual(
            stats['flow_steps'],
            {'pending': 0, 'in_progress': 0, 'done': 0, 'skipped': 0,
             'cancelled': 0},
        )
        self.assertEqual(stats['overrides']['total_decisions'], 0)
        self.assertEqual(stats['overrides']['by_type'], [])
        self.assertIsNone(stats['busiest']['department'])
        self.assertIsNone(stats['busiest']['service_lane'])
        json.dumps(stats)  # must be serializable


class DashboardStatsServiceTests(TestCase):

    def setUp(self):
        self.today = timezone.localdate()
        self.now = _aware(self.today)
        self.other_day = self.today - timedelta(days=2)
        self.other_now = _aware(self.other_day)

        self.patient = Patient.objects.create(
            patient_code='CFP-000001', full_name='Test Patient', age=30)
        self.staff = User.objects.create_user(
            username='dash_staff', password='pass123', role=User.Role.ADMIN)

        self.general = _make_lane('GENERAL_CONSULTATION', 'General Consultation', 45)
        self.emergency = _make_lane('EMERGENCY_ATTENTION', 'Emergency Attention', 100)
        self.diagnostic = _make_lane('DIAGNOSTIC_TEST', 'Diagnostic Test', 55)

        self.dept_med = _make_department('GENERAL_MED', 'General Medicine',
                                         parallel_capacity=2)
        self.dept_diag = _make_department('DIAGNOSTICS', 'Diagnostics',
                                          parallel_capacity=1)

        S = PatientVisit.Status
        self.v_wait = _make_visit(self.patient, 'CFV-000001', self.now,
                                  status=S.WAITING, service_lane=self.general,
                                  department=self.dept_med, priority_score=40)
        self.v_service = _make_visit(self.patient, 'CFV-000002', self.now,
                                     status=S.IN_SERVICE, service_lane=self.general,
                                     department=self.dept_med, priority_score=50)
        self.v_emergency = _make_visit(self.patient, 'CFV-000003', self.now,
                                       status=S.WAITING, service_lane=self.emergency,
                                       department=self.dept_med, priority_score=100)
        self.v_completed = _make_visit(self.patient, 'CFV-000004', self.now,
                                       status=S.COMPLETED, service_lane=self.general,
                                       department=self.dept_med, priority_score=30,
                                       completed_at=self.now)
        self.v_cancelled = _make_visit(self.patient, 'CFV-000005', self.now,
                                       status=S.CANCELLED, service_lane=self.diagnostic,
                                       department=self.dept_diag, priority_score=20,
                                       cancelled_at=self.now)
        self.v_registered = _make_visit(self.patient, 'CFV-000006', self.now,
                                        status=S.REGISTERED, service_lane=self.general,
                                        department=self.dept_med, priority_score=10)
        # Visit from another day; must be excluded from date-scoped counts.
        self.v_old = _make_visit(self.patient, 'CFV-000099', self.other_now,
                                 status=S.WAITING, service_lane=self.general,
                                 department=self.dept_med, priority_score=99)

        Q = QueueEntry
        Q.objects.create(visit=self.v_wait, department=self.dept_med,
                         state=Q.State.QUEUED)
        Q.objects.create(visit=self.v_emergency, department=self.dept_med,
                         state=Q.State.QUEUED)
        Q.objects.create(visit=self.v_service, department=self.dept_med,
                         state=Q.State.IN_SERVICE, started_at=self.now)
        Q.objects.create(visit=self.v_registered, department=self.dept_diag,
                         state=Q.State.QUEUED)
        # A finished entry must not count as active.
        Q.objects.create(visit=self.v_completed, department=self.dept_med,
                         state=Q.State.DONE, completed_at=self.now)

        # Wait-time estimates; latest per visit is what counts.
        _make_estimate(self.v_wait, self.now - timedelta(hours=2), 50, 50, 100)
        _make_estimate(self.v_wait, self.now, 10, 10, 20)
        _make_estimate(self.v_service, self.now, 30, 10, 40)

        plan = VisitFlowPlan.objects.create(visit=self.v_wait,
                                            total_expected_minutes=17)
        DiagnosticStep.objects.create(
            flow_plan=plan, sequence=1,
            step_type=DiagnosticStep.StepType.REGISTRATION, label='Registration',
            expected_minutes=5, status=DiagnosticStep.Status.PENDING)
        DiagnosticStep.objects.create(
            flow_plan=plan, sequence=2,
            step_type=DiagnosticStep.StepType.PAYMENT, label='Payment',
            expected_minutes=5, status=DiagnosticStep.Status.IN_PROGRESS,
            started_at=self.now)
        DiagnosticStep.objects.create(
            flow_plan=plan, sequence=3,
            step_type=DiagnosticStep.StepType.SAMPLE_COLLECTION, label='Sample',
            expected_minutes=7, status=DiagnosticStep.Status.DONE,
            started_at=self.now, completed_at=self.now)
        old_plan = VisitFlowPlan.objects.create(visit=self.v_old,
                                                total_expected_minutes=5)
        DiagnosticStep.objects.create(
            flow_plan=old_plan, sequence=1,
            step_type=DiagnosticStep.StepType.REGISTRATION, label='Registration',
            expected_minutes=5, status=DiagnosticStep.Status.PENDING)

        DT = StaffOverride.DecisionType
        OT = StaffOverride.OverrideType
        _make_override(self.staff, self.now, DT.OVERRIDE_RECOMMENDATION,
                       OT.LANE_CLASSIFICATION, applied=True, visit=self.v_wait)
        _make_override(self.staff, self.now, DT.OVERRIDE_RECOMMENDATION,
                       OT.PRIORITY_SCORE, applied=False, visit=self.v_wait)
        _make_override(self.staff, self.now, DT.ACCEPT_RECOMMENDATION,
                       OT.LANE_CLASSIFICATION, applied=True, visit=self.v_wait)
        _make_override(self.staff, self.other_now, DT.OVERRIDE_RECOMMENDATION,
                       OT.ROUTING, applied=False, visit=self.v_old)

        self.stats = DashboardStatsService.get_today_stats(date=self.today)

    def test_visits_today_counts_day_visits_only(self):
        self.assertEqual(self.stats['summary']['visits_today'], 6)

    def test_status_counts(self):
        summary = self.stats['summary']
        self.assertEqual(summary['active_visits'], 4)
        self.assertEqual(summary['waiting_visits'], 2)
        self.assertEqual(summary['in_service_visits'], 1)
        self.assertEqual(summary['completed_visits'], 1)
        self.assertEqual(summary['cancelled_visits'], 1)

    def test_active_queue_entries_counts_active_states_only(self):
        self.assertEqual(self.stats['summary']['active_queue_entries'], 4)

    def test_emergency_waiting(self):
        self.assertEqual(self.stats['summary']['emergency_waiting'], 1)

    def test_average_wait_and_total(self):
        summary = self.stats['summary']
        self.assertEqual(summary['average_estimated_wait_minutes'], 20.0)
        self.assertEqual(summary['average_total_estimated_minutes'], 30.0)

    def test_override_rate_percent(self):
        self.assertEqual(self.stats['summary']['override_rate_percent'], 66.67)
        self.assertEqual(self.stats['overrides']['override_rate_percent'], 66.67)

    def test_by_service_lane_grouping_and_sort(self):
        lanes = self.stats['by_service_lane']
        self.assertEqual(
            [lane['code'] for lane in lanes],
            ['GENERAL_CONSULTATION', 'EMERGENCY_ATTENTION', 'DIAGNOSTIC_TEST'])
        general = lanes[0]
        self.assertEqual(general['active_visits'], 3)
        self.assertEqual(general['waiting_visits'], 1)
        self.assertEqual(general['completed_visits'], 1)
        self.assertEqual(general['average_priority_score'], 32.5)

    def test_by_department_load_and_overload(self):
        departments = self.stats['by_department']
        self.assertEqual([d['code'] for d in departments],
                         ['GENERAL_MED', 'DIAGNOSTICS'])
        med = departments[0]
        self.assertEqual(med['active_queue_entries'], 3)
        self.assertEqual(med['waiting_entries'], 2)
        self.assertEqual(med['in_service_entries'], 1)
        self.assertEqual(med['parallel_capacity'], 2)
        self.assertEqual(med['load_ratio'], 1.5)
        self.assertTrue(med['is_overloaded'])
        diag = departments[1]
        self.assertEqual(diag['load_ratio'], 1.0)
        self.assertFalse(diag['is_overloaded'])

    def test_flow_steps_counts(self):
        self.assertEqual(
            self.stats['flow_steps'],
            {'pending': 1, 'in_progress': 1, 'done': 1, 'skipped': 0,
             'cancelled': 0})

    def test_overrides_section(self):
        overrides = self.stats['overrides']
        self.assertEqual(overrides['total_decisions'], 3)
        self.assertEqual(overrides['accepted'], 1)
        self.assertEqual(overrides['overridden'], 2)
        self.assertEqual(overrides['applied'], 2)
        self.assertEqual(
            overrides['by_type'],
            [{'override_type': 'LANE_CLASSIFICATION', 'count': 2},
             {'override_type': 'PRIORITY_SCORE', 'count': 1}])

    def test_busiest(self):
        busiest = self.stats['busiest']
        self.assertEqual(busiest['department']['code'], 'GENERAL_MED')
        self.assertEqual(busiest['department']['active_queue_entries'], 3)
        self.assertEqual(busiest['service_lane']['code'], 'GENERAL_CONSULTATION')
        self.assertEqual(busiest['service_lane']['active_visits'], 3)

    def test_date_filtering_excludes_other_days(self):
        self.assertEqual(self.stats['summary']['visits_today'], 6)
        self.assertEqual(self.stats['flow_steps']['pending'], 1)
        self.assertEqual(self.stats['overrides']['total_decisions'], 3)

    def test_output_is_json_serializable(self):
        json.dumps(self.stats)


class DashboardStatsAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.url = reverse('api:dashboard_stats')

    def as_role(self, role):
        user = User.objects.create_user(
            username=f'dashapi_{role.lower()}', password='pass123', role=role)
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def test_admin_allowed(self):
        self.assertEqual(
            self.as_role(User.Role.ADMIN).get(self.url).status_code,
            status.HTTP_200_OK)

    def test_triage_nurse_allowed(self):
        self.assertEqual(
            self.as_role(User.Role.TRIAGE_NURSE).get(self.url).status_code,
            status.HTTP_200_OK)

    def test_front_desk_allowed(self):
        self.assertEqual(
            self.as_role(User.Role.FRONT_DESK).get(self.url).status_code,
            status.HTTP_200_OK)

    def test_provider_denied(self):
        self.assertEqual(
            self.as_role(User.Role.PROVIDER).get(self.url).status_code,
            status.HTTP_403_FORBIDDEN)

    def test_diagnostic_staff_denied(self):
        self.assertEqual(
            self.as_role(User.Role.DIAGNOSTIC_STAFF).get(self.url).status_code,
            status.HTTP_403_FORBIDDEN)

    def test_legacy_advisor_denied(self):
        self.assertEqual(
            self.as_role(User.Role.ADVISOR).get(self.url).status_code,
            status.HTTP_403_FORBIDDEN)

    def test_student_denied(self):
        self.assertEqual(
            self.as_role(User.Role.STUDENT).get(self.url).status_code,
            status.HTTP_403_FORBIDDEN)

    def test_anonymous_denied(self):
        self.assertIn(
            self.client.get(self.url).status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_valid_date_param(self):
        response = self.as_role(User.Role.ADMIN).get(self.url, {'date': '2026-01-15'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['date'], '2026-01-15')

    def test_invalid_date_param_returns_400(self):
        response = self.as_role(User.Role.ADMIN).get(self.url, {'date': 'not-a-date'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_response_shape(self):
        response = self.as_role(User.Role.ADMIN).get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for key in ('date', 'summary', 'by_service_lane', 'by_department',
                    'flow_steps', 'overrides', 'busiest'):
            self.assertIn(key, response.data)


# ===========================================================================
# Synthetic clinic demo data seed (Phase 12)
# ===========================================================================

from io import StringIO

from django.core.management import call_command

from audit.models import AuditLog
from catalog.models import Provider as CatalogProvider
from dashboard.demo_data import (
    DEMO_PASSWORD, PATIENT_CODE_PREFIX, VISIT_CODE_PREFIX, ClinicDemoDataService,
)


class ClinicDemoDataServiceTests(TestCase):
    """Tests for ClinicDemoDataService.seed() correctness."""

    @classmethod
    def setUpTestData(cls):
        cls.counts = ClinicDemoDataService.seed()

    def test_creates_clinic_users_with_correct_roles(self):
        expected = {
            'cf_admin': 'ADMIN',
            'cf_frontdesk': 'FRONT_DESK',
            'cf_triage': 'TRIAGE_NURSE',
            'cf_provider_1': 'PROVIDER',
            'cf_provider_2': 'PROVIDER',
            'cf_diagnostic': 'DIAGNOSTIC_STAFF',
        }
        for username, role in expected.items():
            user = User.objects.get(username=username)
            self.assertEqual(user.role, role)
            self.assertTrue(user.check_password(DEMO_PASSWORD))

    def test_creates_required_departments(self):
        expected_codes = {
            'GENERAL_MED', 'EMERGENCY', 'DIAGNOSTICS', 'REPORT_REVIEW',
            'ADMIN_BILLING', 'PHARMACY',
        }
        actual_codes = set(
            Department.objects.filter(code__in=expected_codes)
            .values_list('code', flat=True)
        )
        self.assertEqual(actual_codes, expected_codes)
        general_med = Department.objects.get(code='GENERAL_MED')
        self.assertEqual(general_med.base_service_minutes, 12)
        self.assertEqual(general_med.parallel_capacity, 2)

    def test_creates_all_seven_service_lanes_with_default_departments(self):
        expected_codes = {code for code, _ in ServiceLane.Code.choices}
        actual_codes = set(ServiceLane.objects.values_list('code', flat=True))
        self.assertEqual(actual_codes, expected_codes)
        for lane in ServiceLane.objects.all():
            self.assertIsNotNone(
                lane.default_department,
                msg=f'{lane.code} should have a default department.',
            )
        emergency_lane = ServiceLane.objects.get(
            code=ServiceLane.Code.EMERGENCY_ATTENTION)
        self.assertEqual(emergency_lane.default_department.code, 'EMERGENCY')
        self.assertEqual(emergency_lane.base_priority, 100)

    def test_creates_providers_with_provider_role_users(self):
        providers = CatalogProvider.objects.all()
        self.assertEqual(providers.count(), 2)
        for provider in providers:
            self.assertEqual(provider.user.role, 'PROVIDER')
        provider_1 = CatalogProvider.objects.get(user__username='cf_provider_1')
        self.assertEqual(provider_1.department.code, 'GENERAL_MED')
        self.assertEqual(provider_1.display_name, 'Dr. Demo Rahman')

    def test_creates_only_synthetic_patients(self):
        demo_patients = Patient.objects.filter(
            patient_code__startswith=PATIENT_CODE_PREFIX)
        self.assertGreaterEqual(demo_patients.count(), 10)
        for patient in demo_patients:
            self.assertTrue(patient.is_synthetic)
            self.assertTrue(patient.phone.startswith('010000000'))

    def test_creates_visits_across_all_seven_service_lanes(self):
        demo_visits = PatientVisit.objects.filter(
            visit_code__startswith=VISIT_CODE_PREFIX)
        self.assertEqual(demo_visits.count(), 10)
        lane_codes = set(
            demo_visits.exclude(service_lane__isnull=True)
            .values_list('service_lane__code', flat=True)
        )
        expected_codes = {code for code, _ in ServiceLane.Code.choices}
        self.assertEqual(lane_codes, expected_codes)

    def test_queue_entries_have_no_duplicate_active_entries(self):
        demo_visits = PatientVisit.objects.filter(
            visit_code__startswith=VISIT_CODE_PREFIX)
        for visit in demo_visits:
            active_count = QueueEntry.objects.filter(
                visit=visit, state__in=QueueEntry.ACTIVE_STATES,
            ).count()
            self.assertLessEqual(
                active_count, 1,
                msg=f'{visit.visit_code} has {active_count} active queue entries.',
            )
        self.assertGreaterEqual(
            QueueEntry.objects.filter(
                visit__visit_code__startswith=VISIT_CODE_PREFIX,
            ).count(), 7,
        )

    def test_creates_classification_results(self):
        demo_visits = PatientVisit.objects.filter(
            visit_code__startswith=VISIT_CODE_PREFIX)
        for visit in demo_visits:
            self.assertTrue(
                ClassificationResult.objects.filter(
                    visit=visit, is_current=True).exists(),
                msg=f'{visit.visit_code} should have a current classification.',
            )

    def test_creates_wait_time_estimates(self):
        estimate_count = WaitTimeEstimate.objects.filter(
            visit__visit_code__startswith=VISIT_CODE_PREFIX,
        ).count()
        self.assertGreaterEqual(estimate_count, 7)

    def test_creates_flow_plans_and_steps(self):
        plans = VisitFlowPlan.objects.filter(
            visit__visit_code__startswith=VISIT_CODE_PREFIX)
        self.assertGreaterEqual(plans.count(), 6)
        for plan in plans:
            self.assertTrue(plan.steps.exists())

    def test_creates_staff_overrides_with_non_blank_reasons(self):
        overrides = StaffOverride.objects.filter(
            visit__visit_code__startswith=VISIT_CODE_PREFIX)
        self.assertGreaterEqual(overrides.count(), 4)
        for override in overrides:
            self.assertTrue(override.reason.strip())
        decision_types = set(overrides.values_list('decision_type', flat=True))
        self.assertIn('ACCEPT_RECOMMENDATION', decision_types)
        self.assertIn('OVERRIDE_RECOMMENDATION', decision_types)
        override_types = set(overrides.values_list('override_type', flat=True))
        self.assertIn('PRIORITY_SCORE', override_types)

    def test_creates_audit_logs_through_service_calls(self):
        expected_actions = {
            'VISIT_CLASSIFICATION_GENERATED',
            'VISIT_PRIORITY_RECALCULATED',
            'WAIT_ESTIMATE_GENERATED',
            'VISIT_FLOW_GENERATED',
            'VISIT_FLOW_STEP_ADVANCED',
            'STAFF_OVERRIDE_RECORDED',
            'STAFF_OVERRIDE_APPLIED',
        }
        actual_actions = set(AuditLog.objects.values_list('action', flat=True))
        for action in expected_actions:
            self.assertIn(action, actual_actions)

    def test_dashboard_stats_are_non_empty_after_seed(self):
        stats = DashboardStatsService.get_today_stats()
        self.assertGreater(stats['summary']['visits_today'], 0)
        self.assertGreater(stats['summary']['active_queue_entries'], 0)
        self.assertTrue(stats['by_service_lane'])
        self.assertTrue(stats['by_department'])
        self.assertGreater(stats['overrides']['total_decisions'], 0)
        self.assertTrue(any(stats['flow_steps'].values()))
        self.assertIsNotNone(stats['busiest']['department'])
        self.assertIsNotNone(stats['busiest']['service_lane'])

    def test_emergency_visit_has_tier_zero_priority_behavior(self):
        emergency_visit = PatientVisit.objects.get(
            visit_code=f'{VISIT_CODE_PREFIX}001')
        self.assertEqual(
            emergency_visit.service_lane.code,
            ServiceLane.Code.EMERGENCY_ATTENTION,
        )
        # Emergency-lane visits sort ahead of every non-emergency visit.
        other_scores = PatientVisit.objects.filter(
            visit_code__startswith=VISIT_CODE_PREFIX,
        ).exclude(pk=emergency_visit.pk).values_list('priority_score', flat=True)
        self.assertTrue(
            all(emergency_visit.priority_score >= score for score in other_scores)
        )

    def test_returned_summary_has_expected_shape(self):
        for key in ('users', 'departments', 'lanes', 'providers', 'patients',
                    'visits', 'queue_entries', 'classifications',
                    'wait_estimates', 'flow_plans', 'overrides'):
            self.assertIn(key, self.counts)
            self.assertIn('created', self.counts[key])
            self.assertIn('existing', self.counts[key])


class ClinicDemoDataIdempotencyTests(TestCase):
    """Running the seed twice must not duplicate core demo data."""

    def test_second_run_creates_nothing_new(self):
        first = ClinicDemoDataService.seed()
        second = ClinicDemoDataService.seed()

        for key in first:
            self.assertEqual(
                second[key]['created'], 0,
                msg=f'Second run should create 0 new {key}, '
                    f'got {second[key]["created"]}.',
            )
            self.assertEqual(second[key]['existing'], first[key]['created'])

        self.assertEqual(User.objects.filter(username__startswith='cf_').count(), 6)
        self.assertEqual(
            Patient.objects.filter(
                patient_code__startswith=PATIENT_CODE_PREFIX).count(), 10,
        )
        self.assertEqual(
            PatientVisit.objects.filter(
                visit_code__startswith=VISIT_CODE_PREFIX).count(), 10,
        )
        self.assertEqual(CatalogProvider.objects.count(), 2)
        self.assertEqual(ServiceLane.objects.count(), 7)

    def test_third_run_is_still_stable(self):
        ClinicDemoDataService.seed()
        ClinicDemoDataService.seed()
        third = ClinicDemoDataService.seed()
        for key in third:
            self.assertEqual(third[key]['created'], 0)


class ClinicDemoDataResetTests(TestCase):
    """Reset must be conservative: only this service's own demo records."""

    def test_reset_removes_and_recreates_demo_visits_and_patients(self):
        ClinicDemoDataService.seed()
        visit_pks_before = set(
            PatientVisit.objects.filter(
                visit_code__startswith=VISIT_CODE_PREFIX,
            ).values_list('pk', flat=True)
        )

        counts = ClinicDemoDataService.seed(reset=True)

        self.assertEqual(counts['visits']['created'], 10)
        self.assertEqual(counts['patients']['created'], 10)
        visit_pks_after = set(
            PatientVisit.objects.filter(
                visit_code__startswith=VISIT_CODE_PREFIX,
            ).values_list('pk', flat=True)
        )
        # Same visit_codes, but freshly created rows (new primary keys).
        self.assertEqual(
            PatientVisit.objects.filter(
                visit_code__startswith=VISIT_CODE_PREFIX).count(), 10,
        )
        self.assertTrue(visit_pks_before.isdisjoint(visit_pks_after))

    def test_reset_does_not_delete_users_departments_or_lanes(self):
        ClinicDemoDataService.seed()
        user_count_before = User.objects.filter(username__startswith='cf_').count()
        dept_count_before = Department.objects.count()
        lane_count_before = ServiceLane.objects.count()

        ClinicDemoDataService.seed(reset=True)

        self.assertEqual(
            User.objects.filter(username__startswith='cf_').count(),
            user_count_before,
        )
        self.assertEqual(Department.objects.count(), dept_count_before)
        self.assertEqual(ServiceLane.objects.count(), lane_count_before)

    def test_reset_does_not_touch_legacy_data(self):
        legacy_user = User.objects.create_user(
            username='legacy_untouched', password='pass123',
            role=User.Role.STUDENT,
        )
        ClinicDemoDataService.seed()
        ClinicDemoDataService.seed(reset=True)
        self.assertTrue(User.objects.filter(pk=legacy_user.pk).exists())


class SeedClinicDemoDataCommandTests(TestCase):
    """Tests for the seed_clinic_demo_data management command."""

    def test_command_runs_successfully(self):
        out = StringIO()
        call_command('seed_clinic_demo_data', stdout=out)
        output = out.getvalue()
        self.assertIn('seed complete', output.lower())
        self.assertTrue(
            PatientVisit.objects.filter(
                visit_code__startswith=VISIT_CODE_PREFIX).exists()
        )

    def test_command_can_run_twice_successfully(self):
        out1 = StringIO()
        call_command('seed_clinic_demo_data', stdout=out1)
        out2 = StringIO()
        call_command('seed_clinic_demo_data', stdout=out2)
        self.assertIn('existing=10', out2.getvalue())
        self.assertEqual(
            PatientVisit.objects.filter(
                visit_code__startswith=VISIT_CODE_PREFIX).count(), 10,
        )

    def test_command_output_includes_useful_summary(self):
        out = StringIO()
        call_command('seed_clinic_demo_data', stdout=out)
        output = out.getvalue()
        for label in ('Clinic staff users', 'Departments', 'Service lanes',
                      'Synthetic patients', 'Patient visits',
                      'Staff overrides'):
            self.assertIn(label, output)
        self.assertIn('synthetic demo data only', output)

    def test_quiet_flag_suppresses_progress_output(self):
        out = StringIO()
        call_command('seed_clinic_demo_data', '--quiet', stdout=out)
        output = out.getvalue()
        self.assertNotIn('Seeding', output)
        self.assertIn('seed complete', output.lower())

    def test_reset_flag_runs_successfully(self):
        call_command('seed_clinic_demo_data')
        out = StringIO()
        call_command('seed_clinic_demo_data', '--reset', stdout=out)
        self.assertIn('Reset:', out.getvalue())
        self.assertEqual(
            PatientVisit.objects.filter(
                visit_code__startswith=VISIT_CODE_PREFIX).count(), 10,
        )


class ClinicDemoDataSafetyTests(TestCase):
    """Synthetic-data safety boundary checks."""

    @classmethod
    def setUpTestData(cls):
        ClinicDemoDataService.seed()

    def test_all_demo_patients_are_synthetic(self):
        demo_patients = Patient.objects.filter(
            patient_code__startswith=PATIENT_CODE_PREFIX)
        self.assertGreaterEqual(demo_patients.count(), 10)
        for patient in demo_patients:
            self.assertTrue(patient.is_synthetic)

    def test_no_real_looking_organization_names(self):
        unsafe_terms = ['hospital', 'medical center', 'clinic ltd', 'nhs',
                        'square hospital', 'apollo']
        haystacks = list(
            Department.objects.values_list('name', flat=True)
        ) + list(ServiceLane.objects.values_list('name', flat=True))
        combined = ' '.join(haystacks).lower()
        for term in unsafe_terms:
            self.assertNotIn(term, combined)

    def test_demo_phone_numbers_are_clearly_fake(self):
        demo_patients = Patient.objects.filter(
            patient_code__startswith=PATIENT_CODE_PREFIX)
        for patient in demo_patients:
            self.assertTrue(patient.phone.startswith('010000000'))


