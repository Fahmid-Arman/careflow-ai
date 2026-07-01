from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from cases.models import SupportRequest, CaseAssignment
from appointments.models import Appointment
from accommodations.models import AccommodationRequest
from audit.utils import log_action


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


