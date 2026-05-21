from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from .models import StudentProfile


class StudentProfileModelTests(TestCase):
    """Tests for the StudentProfile model."""

    def setUp(self):
        self.student = User.objects.create_user(
            username='student_model', password='pass123', role=User.Role.STUDENT
        )

    def test_student_profile_can_be_created(self):
        """A StudentProfile can be created and linked to a User."""
        profile = StudentProfile.objects.create(
            user=self.student,
            student_id='22101001',
            department='Computer Science',
            year_of_study=2,
        )
        self.assertEqual(str(profile), 'student_model — 22101001')
        self.assertEqual(profile.year_of_study, 2)

    def test_student_id_must_be_unique(self):
        """Two profiles cannot share the same student_id."""
        from django.db import IntegrityError
        StudentProfile.objects.create(
            user=self.student,
            student_id='22101002',
            department='CSE',
            year_of_study=1,
        )
        other_student = User.objects.create_user(
            username='other_student', password='pass', role=User.Role.STUDENT
        )
        with self.assertRaises(IntegrityError):
            StudentProfile.objects.create(
                user=other_student,
                student_id='22101002',   # duplicate!
                department='EEE',
                year_of_study=1,
            )

    def test_year_of_study_validation_too_low(self):
        """year_of_study = 0 should fail model validation."""
        from django.core.exceptions import ValidationError
        profile = StudentProfile(
            user=self.student,
            student_id='22101003',
            department='CSE',
            year_of_study=0,
        )
        with self.assertRaises(ValidationError):
            profile.full_clean()

    def test_year_of_study_validation_too_high(self):
        """year_of_study = 7 should fail model validation."""
        from django.core.exceptions import ValidationError
        profile = StudentProfile(
            user=self.student,
            student_id='22101004',
            department='CSE',
            year_of_study=7,
        )
        with self.assertRaises(ValidationError):
            profile.full_clean()

    def test_year_of_study_boundary_values_pass(self):
        """year_of_study = 1 and 6 should both pass validation."""
        from django.core.exceptions import ValidationError
        for year, sid in [(1, '22101010'), (6, '22101011')]:
            profile = StudentProfile(
                user=self.student,
                student_id=sid,
                department='CSE',
                year_of_study=year,
            )
            try:
                profile.full_clean()
            except ValidationError:
                self.fail(f'year_of_study={year} should be valid but raised ValidationError')


class ProfileDetailViewTests(TestCase):
    """Tests for the profile detail view."""

    def setUp(self):
        self.client = Client()
        self.student = User.objects.create_user(
            username='viewstudent', password='pass123', role=User.Role.STUDENT
        )
        self.profile = StudentProfile.objects.create(
            user=self.student,
            student_id='22101020',
            department='CSE',
            year_of_study=3,
        )
        self.detail_url = reverse('students:profile_detail')

    def test_logged_in_student_can_view_profile(self):
        """GET /students/profile/ for a student with a profile returns 200."""
        self.client.force_login(self.student)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'students/profile_detail.html')

    def test_unauthenticated_user_is_redirected(self):
        """GET /students/profile/ without login redirects to login page."""
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('login', response.url)

    def test_non_student_cannot_access_profile_detail(self):
        """An advisor accessing /students/profile/ should be redirected."""
        advisor = User.objects.create_user(
            username='advisorview', password='pass', role=User.Role.ADVISOR
        )
        self.client.force_login(advisor)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 302)

    def test_student_without_profile_is_redirected_to_create(self):
        """A student with no profile visiting /students/profile/ is sent to /students/profile/edit/."""
        new_student = User.objects.create_user(
            username='noprofile', password='pass', role=User.Role.STUDENT
        )
        self.client.force_login(new_student)
        response = self.client.get(self.detail_url)
        self.assertRedirects(response, reverse('students:profile_edit'))


class ProfileEditViewTests(TestCase):
    """Tests for the profile create/update view."""

    def setUp(self):
        self.client = Client()
        self.student = User.objects.create_user(
            username='editstudent', password='pass123', role=User.Role.STUDENT
        )
        self.edit_url = reverse('students:profile_edit')

    def test_logged_in_student_can_access_profile_form(self):
        """GET /students/profile/edit/ for a student returns HTTP 200."""
        self.client.force_login(self.student)
        response = self.client.get(self.edit_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'students/profile_form.html')

    def test_unauthenticated_user_is_redirected_from_edit(self):
        """GET /students/profile/edit/ without login redirects to login."""
        response = self.client.get(self.edit_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('login', response.url)

    def test_student_can_create_profile(self):
        """POST valid data to /students/profile/edit/ creates a profile."""
        self.client.force_login(self.student)
        response = self.client.post(self.edit_url, {
            'student_id':    '22101099',
            'department':    'Computer Science',
            'year_of_study': 2,
            'phone_number':  '+8801700000000',
            'emergency_contact': '+8801800000000',
            'address':       '123 Test Street, Dhaka',
        })
        self.assertRedirects(response, reverse('students:profile_detail'))
        self.assertTrue(StudentProfile.objects.filter(user=self.student).exists())

    def test_non_student_role_cannot_access_profile_edit(self):
        """A support officer trying to access /students/profile/edit/ is redirected."""
        for role in [User.Role.SUPPORT_OFFICER, User.Role.ADVISOR, User.Role.REVIEWER, User.Role.ADMIN]:
            user = User.objects.create_user(
                username=f'role_{role}', password='pass', role=role
            )
            self.client.force_login(user)
            response = self.client.get(self.edit_url)
            self.assertEqual(response.status_code, 302,
                             msg=f'Role {role} should not access profile edit')
