from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from .models import AccommodationRequest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def make_user(username, role, password='pass123'):
    return User.objects.create_user(username=username, password=password, role=role)


def make_accommodation_request(student, accommodation_type='DEADLINE_EXTENSION',
                                reason='Need extra time', supporting_info='Medical condition.'):
    return AccommodationRequest.objects.create(
        student=student,
        accommodation_type=accommodation_type,
        reason=reason,
        supporting_info=supporting_info,
    )


# ============================================================
# Model Tests
# ============================================================

class AccommodationRequestModelTests(TestCase):

    def setUp(self):
        self.student     = make_user('m_student',  User.Role.STUDENT)
        self.non_student = make_user('m_advisor',  User.Role.ADVISOR)

    def test_accommodation_request_can_be_created_by_student(self):
        req = make_accommodation_request(self.student)
        self.assertIn(self.student.username, str(req))
        self.assertIn('Submitted', str(req))

    def test_default_status_is_submitted(self):
        req = make_accommodation_request(self.student)
        self.assertEqual(req.status, AccommodationRequest.Status.SUBMITTED)

    def test_non_student_cannot_be_student_field(self):
        from django.core.exceptions import ValidationError
        req = AccommodationRequest(
            student=self.non_student,   # wrong role!
            accommodation_type='DEADLINE_EXTENSION',
            reason='Test reason',
            supporting_info='Supporting details here.',
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_reason_cannot_be_empty(self):
        from django.core.exceptions import ValidationError
        req = AccommodationRequest(
            student=self.student,
            accommodation_type='EXAM_SUPPORT',
            reason='   ',   # blank!
            supporting_info='Some details.',
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_supporting_info_cannot_be_empty(self):
        from django.core.exceptions import ValidationError
        req = AccommodationRequest(
            student=self.student,
            accommodation_type='EXAM_SUPPORT',
            reason='Valid reason',
            supporting_info='   ',   # blank!
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_ordering_is_newest_first(self):
        req1 = make_accommodation_request(self.student, reason='First request')
        req2 = make_accommodation_request(self.student, reason='Second request')
        all_reqs = list(AccommodationRequest.objects.all())
        self.assertEqual(all_reqs[0], req2)
        self.assertEqual(all_reqs[1], req1)


# ============================================================
# Submit View Tests
# ============================================================

class SubmitAccommodationViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('sv_student',  User.Role.STUDENT)
        self.advisor  = make_user('sv_advisor',  User.Role.ADVISOR)
        self.officer  = make_user('sv_officer',  User.Role.SUPPORT_OFFICER)
        self.reviewer = make_user('sv_reviewer', User.Role.REVIEWER)
        self.admin    = make_user('sv_admin',    User.Role.ADMIN)
        self.url      = reverse('accommodations:submit_accommodation')

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_student_can_access_submit_form(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accommodations/accommodation_form.html')

    def test_student_can_submit_accommodation_request(self):
        self.client.force_login(self.student)
        response = self.client.post(self.url, {
            'accommodation_type': 'DEADLINE_EXTENSION',
            'reason':             'Medical issue',
            'supporting_info':    'I have a doctor\'s note.',
        })
        self.assertRedirects(response, reverse('accommodations:my_accommodations'))
        self.assertTrue(AccommodationRequest.objects.filter(student=self.student).exists())

    def test_advisor_cannot_submit_accommodation_request(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_support_officer_cannot_submit_accommodation_request(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_cannot_submit_accommodation_request(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_admin_cannot_submit_accommodation_request(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# My Accommodations View Tests
# ============================================================

class MyAccommodationsViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('ma_student',  User.Role.STUDENT)
        self.student2 = make_user('ma_student2', User.Role.STUDENT)
        self.advisor  = make_user('ma_advisor',  User.Role.ADVISOR)
        make_accommodation_request(self.student,  reason='My request')
        make_accommodation_request(self.student2, reason='Other request')
        self.url = reverse('accommodations:my_accommodations')

    def test_student_can_view_own_accommodation_requests(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accommodations/my_accommodations.html')
        self.assertContains(response, 'My request')

    def test_student_cannot_see_other_students_requests(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertNotContains(response, 'Other request')

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_non_student_cannot_access_my_accommodations(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Accommodation Detail View Tests
# ============================================================

class AccommodationDetailViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('ad_student',  User.Role.STUDENT)
        self.student2 = make_user('ad_student2', User.Role.STUDENT)
        self.reviewer = make_user('ad_reviewer', User.Role.REVIEWER)
        self.admin    = make_user('ad_admin',    User.Role.ADMIN)
        self.officer  = make_user('ad_officer',  User.Role.SUPPORT_OFFICER)
        self.advisor  = make_user('ad_advisor',  User.Role.ADVISOR)
        self.req      = make_accommodation_request(self.student)
        self.url      = reverse('accommodations:accommodation_detail', args=[self.req.pk])

    def test_student_can_view_own_request(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accommodations/accommodation_detail.html')

    def test_student_cannot_view_another_students_request(self):
        self.client.force_login(self.student2)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_can_view_accommodation_detail(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_admin_can_view_accommodation_detail(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_support_officer_cannot_view_accommodation_detail(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_cannot_view_accommodation_detail(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# All Accommodations View Tests
# ============================================================

class AllAccommodationsViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.reviewer = make_user('al_reviewer', User.Role.REVIEWER)
        self.admin    = make_user('al_admin',    User.Role.ADMIN)
        self.student  = make_user('al_student',  User.Role.STUDENT)
        self.officer  = make_user('al_officer',  User.Role.SUPPORT_OFFICER)
        self.advisor  = make_user('al_advisor',  User.Role.ADVISOR)
        self.url      = reverse('accommodations:all_accommodations')

    def test_reviewer_can_view_all_accommodation_requests(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accommodations/all_accommodations.html')

    def test_admin_can_view_all_accommodation_requests(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_support_officer_cannot_view_all_accommodations(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_cannot_view_all_accommodations(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_student_cannot_view_all_accommodations(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
