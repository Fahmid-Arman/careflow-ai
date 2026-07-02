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
    DiagnosticStep, PatientVisit, QueueEntry, StaffOverride, VisitFlowPlan,
    WaitTimeEstimate,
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


