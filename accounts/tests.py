from django.test import TestCase, Client
from django.urls import reverse

from .models import User


# ============================================================
# Model Tests (from Commit 3)
# ============================================================

class UserModelTests(TestCase):
    """Basic tests for the custom User model."""

    def test_user_default_role_is_student(self):
        """A newly created user should have the STUDENT role by default."""
        user = User.objects.create_user(username='teststudent', password='testpass123')
        self.assertEqual(user.role, User.Role.STUDENT)

    def test_user_with_advisor_role(self):
        """A user created with ADVISOR role should have that role stored correctly."""
        user = User.objects.create_user(
            username='testadvisor', password='testpass123', role=User.Role.ADVISOR
        )
        self.assertEqual(user.role, User.Role.ADVISOR)

    def test_is_student_property_true(self):
        """is_student should return True when role is STUDENT."""
        user = User.objects.create_user(username='student1', password='pass', role=User.Role.STUDENT)
        self.assertTrue(user.is_student)

    def test_is_student_property_false(self):
        """is_student should return False when role is not STUDENT."""
        user = User.objects.create_user(username='officer1', password='pass', role=User.Role.SUPPORT_OFFICER)
        self.assertFalse(user.is_student)

    def test_is_support_officer_property(self):
        """is_support_officer should return True when role is SUPPORT_OFFICER."""
        user = User.objects.create_user(username='officer2', password='pass', role=User.Role.SUPPORT_OFFICER)
        self.assertTrue(user.is_support_officer)
        self.assertFalse(user.is_advisor)

    def test_is_advisor_property(self):
        """is_advisor should return True when role is ADVISOR."""
        user = User.objects.create_user(username='advisor1', password='pass', role=User.Role.ADVISOR)
        self.assertTrue(user.is_advisor)
        self.assertFalse(user.is_student)

    def test_is_reviewer_property(self):
        """is_reviewer should return True when role is REVIEWER."""
        user = User.objects.create_user(username='reviewer1', password='pass', role=User.Role.REVIEWER)
        self.assertTrue(user.is_reviewer)
        self.assertFalse(user.is_admin_role)

    def test_is_admin_role_property(self):
        """is_admin_role should return True when role is ADMIN."""
        user = User.objects.create_user(username='admin1', password='pass', role=User.Role.ADMIN)
        self.assertTrue(user.is_admin_role)
        self.assertFalse(user.is_student)

    def test_str_representation(self):
        """__str__ should return 'username (role display name)'."""
        user = User.objects.create_user(username='john', password='pass', role=User.Role.ADVISOR)
        self.assertEqual(str(user), 'john (Advisor / Counselor)')


# ============================================================
# View Tests (Commit 4B)
# ============================================================

class RegisterViewTests(TestCase):
    """Tests for the register view."""

    def setUp(self):
        self.client = Client()
        self.register_url = reverse('accounts:register')

    def test_register_page_loads(self):
        """GET /accounts/register/ should return HTTP 200."""
        response = self.client.get(self.register_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/register.html')

    def test_register_page_contains_form(self):
        """Register page should contain a form element."""
        response = self.client.get(self.register_url)
        self.assertContains(response, '<form')

    def test_user_can_register(self):
        """POST with valid data should create a new user and redirect to login."""
        response = self.client.post(self.register_url, {
            'username':   'newstudent',
            'email':      'newstudent@example.com',
            'first_name': 'New',
            'last_name':  'Student',
            'role':       User.Role.STUDENT,
            'password1':  'StrongPass123!',
            'password2':  'StrongPass123!',
        })
        # Should redirect to login after successful registration
        self.assertRedirects(response, reverse('accounts:login'))
        # User should now exist in the database
        self.assertTrue(User.objects.filter(username='newstudent').exists())

    def test_register_with_mismatched_passwords_fails(self):
        """POST with mismatched passwords should re-render the form with errors."""
        response = self.client.post(self.register_url, {
            'username':  'baduser',
            'password1': 'StrongPass123!',
            'password2': 'WrongPass456!',
            'role':      User.Role.STUDENT,
        })
        # Should stay on register page (not redirect)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/register.html')
        # User should NOT be created
        self.assertFalse(User.objects.filter(username='baduser').exists())

    def test_authenticated_user_redirected_away_from_register(self):
        """A logged-in user visiting /accounts/register/ should be redirected."""
        user = User.objects.create_user(username='existing', password='pass123', role=User.Role.STUDENT)
        self.client.force_login(user)
        response = self.client.get(self.register_url)
        self.assertEqual(response.status_code, 302)


class LoginViewTests(TestCase):
    """Tests for the login view."""

    def setUp(self):
        self.client = Client()
        self.login_url = reverse('accounts:login')
        self.user = User.objects.create_user(
            username='testlogin',
            password='TestPass123!',
            role=User.Role.STUDENT,
        )

    def test_login_page_loads(self):
        """GET /accounts/login/ should return HTTP 200."""
        response = self.client.get(self.login_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/login.html')

    def test_login_page_contains_form(self):
        """Login page should contain a form element."""
        response = self.client.get(self.login_url)
        self.assertContains(response, '<form')

    def test_user_can_login_with_valid_credentials(self):
        """POST with correct credentials should log in the user and redirect."""
        response = self.client.post(self.login_url, {
            'username': 'testlogin',
            'password': 'TestPass123!',
        })
        # Should redirect to student dashboard
        self.assertRedirects(response, reverse('dashboard:student_dashboard'))

    def test_login_with_wrong_password_fails(self):
        """POST with wrong password should re-render the login page."""
        response = self.client.post(self.login_url, {
            'username': 'testlogin',
            'password': 'WrongPassword!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/login.html')

    def test_authenticated_user_redirected_away_from_login(self):
        """A logged-in user visiting /accounts/login/ should be redirected."""
        self.client.force_login(self.user)
        response = self.client.get(self.login_url)
        self.assertEqual(response.status_code, 302)


class LogoutViewTests(TestCase):
    """Tests for the logout view."""

    def setUp(self):
        self.client = Client()
        self.logout_url = reverse('accounts:logout')
        self.user = User.objects.create_user(username='logoutuser', password='pass123')

    def test_user_can_logout(self):
        """Visiting /accounts/logout/ should log out the user and redirect to login."""
        self.client.force_login(self.user)
        response = self.client.get(self.logout_url)
        self.assertRedirects(response, reverse('accounts:login'))

    def test_user_is_logged_out_after_logout_view(self):
        """After logout, accessing a protected page should redirect to login."""
        self.client.force_login(self.user)
        self.client.get(self.logout_url)
        # Try accessing student dashboard — should be redirected to login
        response = self.client.get(reverse('dashboard:student_dashboard'))
        self.assertEqual(response.status_code, 302)
