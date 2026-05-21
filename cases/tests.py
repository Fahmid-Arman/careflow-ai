from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from .models import SupportRequest


# ============================================================
# Model Tests
# ============================================================

class SupportRequestModelTests(TestCase):

    def setUp(self):
        self.student = User.objects.create_user(
            username='model_student', password='pass', role=User.Role.STUDENT
        )
        self.non_student = User.objects.create_user(
            username='model_advisor', password='pass', role=User.Role.ADVISOR
        )

    def test_support_request_can_be_created(self):
        """A SupportRequest can be created and linked to a student."""
        req = SupportRequest.objects.create(
            student=self.student,
            request_type=SupportRequest.RequestType.ACADEMIC,
            subject='Need exam deferral',
            description='I was sick during the exam.',
        )
        self.assertEqual(str(req), 'Need exam deferral — model_student')

    def test_default_status_is_pending(self):
        """A newly created SupportRequest should have PENDING status."""
        req = SupportRequest.objects.create(
            student=self.student,
            request_type=SupportRequest.RequestType.PERSONAL,
            subject='Personal issue',
            description='Need personal support.',
        )
        self.assertEqual(req.status, SupportRequest.Status.PENDING)

    def test_non_student_role_fails_clean_validation(self):
        """Saving a SupportRequest with a non-student user should fail model clean()."""
        from django.core.exceptions import ValidationError
        req = SupportRequest(
            student=self.non_student,
            request_type=SupportRequest.RequestType.ACADEMIC,
            subject='Test subject',
            description='Test description.',
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_ordering_is_newest_first(self):
        """SupportRequests should be ordered newest first."""
        req1 = SupportRequest.objects.create(
            student=self.student, request_type='ACADEMIC',
            subject='First', description='desc'
        )
        req2 = SupportRequest.objects.create(
            student=self.student, request_type='PERSONAL',
            subject='Second', description='desc'
        )
        all_reqs = list(SupportRequest.objects.all())
        self.assertEqual(all_reqs[0], req2)   # newest first
        self.assertEqual(all_reqs[1], req1)


# ============================================================
# Submit Support Request View Tests
# ============================================================

class SubmitSupportRequestViewTests(TestCase):

    def setUp(self):
        self.client = Client()
        self.student = User.objects.create_user(
            username='submit_student', password='pass', role=User.Role.STUDENT
        )
        self.advisor = User.objects.create_user(
            username='submit_advisor', password='pass', role=User.Role.ADVISOR
        )
        self.url = reverse('cases:submit')

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('login', response.url)

    def test_logged_in_student_can_access_submit_form(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'cases/support_request_form.html')

    def test_non_student_cannot_access_submit_form(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_student_can_submit_support_request(self):
        self.client.force_login(self.student)
        response = self.client.post(self.url, {
            'request_type': 'ACADEMIC',
            'subject':      'Need help with assignment',
            'description':  'I am struggling with my final project.',
        })
        self.assertRedirects(response, reverse('cases:my_support_requests'))
        self.assertTrue(SupportRequest.objects.filter(student=self.student).exists())


# ============================================================
# My Support Requests View Tests
# ============================================================

class MySupportRequestsViewTests(TestCase):

    def setUp(self):
        self.client = Client()
        self.student = User.objects.create_user(
            username='my_student', password='pass', role=User.Role.STUDENT
        )
        self.other_student = User.objects.create_user(
            username='other_student', password='pass', role=User.Role.STUDENT
        )
        # Create requests for each student
        self.req1 = SupportRequest.objects.create(
            student=self.student, request_type='ACADEMIC',
            subject='My request', description='desc'
        )
        self.req2 = SupportRequest.objects.create(
            student=self.other_student, request_type='PERSONAL',
            subject='Other request', description='desc'
        )
        self.url = reverse('cases:my_support_requests')

    def test_student_can_view_own_requests(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'My request')

    def test_student_cannot_see_other_students_requests(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertNotContains(response, 'Other request')

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Support Request Detail View Tests
# ============================================================

class SupportRequestDetailViewTests(TestCase):

    def setUp(self):
        self.client = Client()
        self.student = User.objects.create_user(
            username='detail_student', password='pass', role=User.Role.STUDENT
        )
        self.other_student = User.objects.create_user(
            username='detail_other', password='pass', role=User.Role.STUDENT
        )
        self.officer = User.objects.create_user(
            username='detail_officer', password='pass', role=User.Role.SUPPORT_OFFICER
        )
        self.req = SupportRequest.objects.create(
            student=self.student, request_type='ACADEMIC',
            subject='Detail subject', description='Detail description'
        )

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


# ============================================================
# All Support Requests View Tests
# ============================================================

class AllSupportRequestsViewTests(TestCase):

    def setUp(self):
        self.client = Client()
        self.officer = User.objects.create_user(
            username='all_officer', password='pass', role=User.Role.SUPPORT_OFFICER
        )
        self.admin = User.objects.create_user(
            username='all_admin', password='pass', role=User.Role.ADMIN
        )
        self.advisor = User.objects.create_user(
            username='all_advisor', password='pass', role=User.Role.ADVISOR
        )
        self.reviewer = User.objects.create_user(
            username='all_reviewer', password='pass', role=User.Role.REVIEWER
        )
        self.url = reverse('cases:all_requests')

    def test_support_officer_can_view_all_requests(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'cases/all_support_requests.html')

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
