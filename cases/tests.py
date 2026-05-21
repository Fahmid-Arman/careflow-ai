from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from .models import CaseAssignment, SupportRequest


# ============================================================
# Helper: create users quickly
# ============================================================
def make_user(username, role, password='pass123'):
    return User.objects.create_user(username=username, password=password, role=role)


def make_request(student, subject='Test request', description='Test desc',
                 request_type='ACADEMIC', status='PENDING'):
    return SupportRequest.objects.create(
        student=student,
        request_type=request_type,
        subject=subject,
        description=description,
        status=status,
    )


# ============================================================
# Existing SupportRequest Model Tests (Commit 6)
# ============================================================

class SupportRequestModelTests(TestCase):

    def setUp(self):
        self.student = make_user('model_student', User.Role.STUDENT)
        self.non_student = make_user('model_advisor', User.Role.ADVISOR)

    def test_support_request_can_be_created(self):
        req = SupportRequest.objects.create(
            student=self.student, request_type='ACADEMIC',
            subject='Need exam deferral', description='I was sick.',
        )
        self.assertEqual(str(req), 'Need exam deferral — model_student')

    def test_default_status_is_pending(self):
        req = make_request(self.student)
        self.assertEqual(req.status, SupportRequest.Status.PENDING)

    def test_non_student_role_fails_clean_validation(self):
        from django.core.exceptions import ValidationError
        req = SupportRequest(
            student=self.non_student, request_type='ACADEMIC',
            subject='Test', description='Test.',
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_ordering_is_newest_first(self):
        req1 = make_request(self.student, subject='First')
        req2 = make_request(self.student, subject='Second')
        all_reqs = list(SupportRequest.objects.all())
        self.assertEqual(all_reqs[0], req2)
        self.assertEqual(all_reqs[1], req1)


# ============================================================
# Existing View Tests (Commit 6)
# ============================================================

class SubmitSupportRequestViewTests(TestCase):

    def setUp(self):
        self.client  = Client()
        self.student = make_user('submit_student', User.Role.STUDENT)
        self.advisor = make_user('submit_advisor', User.Role.ADVISOR)
        self.url     = reverse('cases:submit')

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_logged_in_student_can_access_submit_form(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_non_student_cannot_access_submit_form(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_student_can_submit_support_request(self):
        self.client.force_login(self.student)
        response = self.client.post(self.url, {
            'request_type': 'ACADEMIC',
            'subject':      'Need help',
            'description':  'I am struggling.',
        })
        self.assertRedirects(response, reverse('cases:my_support_requests'))
        self.assertTrue(SupportRequest.objects.filter(student=self.student).exists())


class MySupportRequestsViewTests(TestCase):

    def setUp(self):
        self.client        = Client()
        self.student       = make_user('my_student', User.Role.STUDENT)
        self.other_student = make_user('other_student', User.Role.STUDENT)
        self.req1 = make_request(self.student, subject='My request')
        self.req2 = make_request(self.other_student, subject='Other request')
        self.url  = reverse('cases:my_support_requests')

    def test_student_can_view_own_requests(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertContains(response, 'My request')

    def test_student_cannot_see_other_students_requests(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertNotContains(response, 'Other request')

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


class SupportRequestDetailViewTests(TestCase):

    def setUp(self):
        self.client        = Client()
        self.student       = make_user('detail_student', User.Role.STUDENT)
        self.other_student = make_user('detail_other', User.Role.STUDENT)
        self.officer       = make_user('detail_officer', User.Role.SUPPORT_OFFICER)
        self.req = make_request(self.student, subject='Detail subject')

    def test_student_can_view_own_request_detail(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse('cases:detail', args=[self.req.pk]))
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_view_another_students_request(self):
        self.client.force_login(self.other_student)
        response = self.client.get(reverse('cases:detail', args=[self.req.pk]))
        self.assertEqual(response.status_code, 302)

    def test_support_officer_can_view_any_request(self):
        self.client.force_login(self.officer)
        response = self.client.get(reverse('cases:detail', args=[self.req.pk]))
        self.assertEqual(response.status_code, 200)


class AllSupportRequestsViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.officer  = make_user('all_officer', User.Role.SUPPORT_OFFICER)
        self.admin    = make_user('all_admin', User.Role.ADMIN)
        self.advisor  = make_user('all_advisor', User.Role.ADVISOR)
        self.reviewer = make_user('all_reviewer', User.Role.REVIEWER)
        self.url      = reverse('cases:all_requests')

    def test_support_officer_can_view_all_requests(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_admin_can_view_all_requests(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_advisor_cannot_view_all_requests(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_cannot_view_all_requests(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# NEW: CaseAssignment Model Tests (Commit 7)
# ============================================================

class CaseAssignmentModelTests(TestCase):

    def setUp(self):
        self.student = make_user('ca_student', User.Role.STUDENT)
        self.advisor = make_user('ca_advisor', User.Role.ADVISOR)
        self.officer = make_user('ca_officer', User.Role.SUPPORT_OFFICER)
        self.admin   = make_user('ca_admin',   User.Role.ADMIN)
        self.req     = make_request(self.student)

    def test_valid_assignment_can_be_created(self):
        assignment = CaseAssignment.objects.create(
            support_request=self.req,
            assigned_to=self.advisor,
            assigned_by=self.officer,
        )
        self.assertIn(self.advisor.username, str(assignment))

    def test_assigned_to_must_be_advisor(self):
        from django.core.exceptions import ValidationError
        assignment = CaseAssignment(
            support_request=self.req,
            assigned_to=self.officer,   # wrong role!
            assigned_by=self.officer,
        )
        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_assigned_by_must_be_officer_or_admin(self):
        from django.core.exceptions import ValidationError
        assignment = CaseAssignment(
            support_request=self.req,
            assigned_to=self.advisor,
            assigned_by=self.student,   # wrong role!
        )
        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_admin_can_be_assigned_by(self):
        """Admin should be a valid assigned_by."""
        assignment = CaseAssignment(
            support_request=self.req,
            assigned_to=self.advisor,
            assigned_by=self.admin,
        )
        try:
            assignment.full_clean()
        except Exception as e:
            self.fail(f'Admin assigned_by raised unexpected error: {e}')

    def test_cannot_assign_closed_request(self):
        from django.core.exceptions import ValidationError
        closed_req = make_request(self.student, subject='Closed', status='CLOSED')
        assignment = CaseAssignment(
            support_request=closed_req,
            assigned_to=self.advisor,
            assigned_by=self.officer,
        )
        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_one_request_cannot_have_two_assignments(self):
        from django.db import IntegrityError
        CaseAssignment.objects.create(
            support_request=self.req,
            assigned_to=self.advisor,
            assigned_by=self.officer,
        )
        advisor2 = make_user('ca_advisor2', User.Role.ADVISOR)
        with self.assertRaises(IntegrityError):
            CaseAssignment.objects.create(
                support_request=self.req,   # same request!
                assigned_to=advisor2,
                assigned_by=self.officer,
            )


# ============================================================
# NEW: Assign Case View Tests (Commit 7)
# ============================================================

class AssignCaseViewTests(TestCase):

    def setUp(self):
        self.client  = Client()
        self.student = make_user('av_student', User.Role.STUDENT)
        self.officer = make_user('av_officer', User.Role.SUPPORT_OFFICER)
        self.admin   = make_user('av_admin',   User.Role.ADMIN)
        self.advisor = make_user('av_advisor', User.Role.ADVISOR)
        self.reviewer = make_user('av_reviewer', User.Role.REVIEWER)
        self.req = make_request(self.student)
        self.url = reverse('cases:assign_case', args=[self.req.pk])

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_support_officer_can_access_assign_page(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'cases/case_assignment_form.html')

    def test_admin_can_access_assign_page(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_access_assign_page(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_cannot_access_assign_page(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_cannot_access_assign_page(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_support_officer_can_assign_pending_request(self):
        """Valid POST creates CaseAssignment and redirects to detail."""
        self.client.force_login(self.officer)
        response = self.client.post(self.url, {
            'assigned_to': self.advisor.pk,
            'notes': 'Please handle this student.',
        })
        self.assertRedirects(response, reverse('cases:detail', args=[self.req.pk]))
        self.assertTrue(CaseAssignment.objects.filter(support_request=self.req).exists())

    def test_assignment_changes_request_status_to_in_progress(self):
        """After assignment, SupportRequest status should be IN_PROGRESS."""
        self.client.force_login(self.officer)
        self.client.post(self.url, {
            'assigned_to': self.advisor.pk,
            'notes': '',
        })
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, SupportRequest.Status.IN_PROGRESS)

    def test_already_assigned_request_cannot_be_assigned_again(self):
        """Assigning an already-assigned request redirects with a warning."""
        CaseAssignment.objects.create(
            support_request=self.req,
            assigned_to=self.advisor,
            assigned_by=self.officer,
        )
        self.req.status = SupportRequest.Status.IN_PROGRESS
        self.req.save()

        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# NEW: Assigned Cases View Tests (Commit 7)
# ============================================================

class AssignedCasesViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('acv_student', User.Role.STUDENT)
        self.advisor  = make_user('acv_advisor', User.Role.ADVISOR)
        self.advisor2 = make_user('acv_advisor2', User.Role.ADVISOR)
        self.officer  = make_user('acv_officer', User.Role.SUPPORT_OFFICER)
        self.reviewer = make_user('acv_reviewer', User.Role.REVIEWER)

        self.req = make_request(self.student, subject='Advisor case')
        self.assignment = CaseAssignment.objects.create(
            support_request=self.req,
            assigned_to=self.advisor,
            assigned_by=self.officer,
        )
        self.url = reverse('cases:assigned_cases')

    def test_advisor_can_see_assigned_cases(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'cases/assigned_cases.html')
        self.assertContains(response, 'Advisor case')

    def test_advisor_cannot_see_other_advisors_cases(self):
        self.client.force_login(self.advisor2)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Advisor case')

    def test_student_cannot_access_assigned_cases(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_support_officer_cannot_access_assigned_cases(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_cannot_access_assigned_cases(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
