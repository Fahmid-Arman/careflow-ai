from django.test import TestCase, Client
from django.urls import reverse

from .models import User


# ============================================================
# User model
# ============================================================

class UserModelTests(TestCase):
    """Basic tests for the custom User model."""

    def test_user_default_role_is_front_desk(self):
        """A newly created user defaults to the FRONT_DESK role."""
        user = User.objects.create_user(username='newstaff', password='testpass123')
        self.assertEqual(user.role, User.Role.FRONT_DESK)

    def test_user_with_provider_role(self):
        """A user created with the PROVIDER role stores it correctly."""
        user = User.objects.create_user(
            username='testprovider', password='testpass123',
            role=User.Role.PROVIDER,
        )
        self.assertEqual(user.role, User.Role.PROVIDER)

    def test_str_representation(self):
        """__str__ should return 'username (role display name)'."""
        user = User.objects.create_user(
            username='john', password='pass', role=User.Role.PROVIDER,
        )
        self.assertEqual(str(user), 'john (Doctor / Provider)')


# ============================================================
# Clinic staff roles
# ============================================================

class ClinicRoleModelTests(TestCase):
    """Tests for the final clinic staff role enum and helper properties."""

    def test_role_enum_has_exactly_five_clinic_roles(self):
        expected = {
            'ADMIN', 'FRONT_DESK', 'TRIAGE_NURSE', 'PROVIDER',
            'DIAGNOSTIC_STAFF',
        }
        self.assertEqual(set(User.Role.values), expected)

    def test_clinic_role_labels(self):
        self.assertEqual(User.Role.ADMIN.label, 'Admin')
        self.assertEqual(User.Role.FRONT_DESK.label, 'Front Desk Officer')
        self.assertEqual(User.Role.TRIAGE_NURSE.label, 'Triage Nurse')
        self.assertEqual(User.Role.PROVIDER.label, 'Doctor / Provider')
        self.assertEqual(User.Role.DIAGNOSTIC_STAFF.label, 'Diagnostic Staff')

    def test_legacy_role_values_are_removed(self):
        for legacy in ('STUDENT', 'SUPPORT_OFFICER', 'ADVISOR', 'REVIEWER'):
            self.assertNotIn(legacy, User.Role.values)

    def test_legacy_helper_properties_are_removed(self):
        user = User.objects.create_user(username='helper_check', password='pass')
        for legacy_helper in ('is_student', 'is_support_officer',
                              'is_advisor', 'is_reviewer'):
            self.assertFalse(hasattr(user, legacy_helper))

    def test_is_admin_role_property(self):
        user = User.objects.create_user(
            username='adm1', password='pass', role=User.Role.ADMIN,
        )
        self.assertTrue(user.is_admin_role)
        self.assertFalse(user.is_front_desk)

    def test_is_front_desk_property(self):
        user = User.objects.create_user(
            username='fd1', password='pass', role=User.Role.FRONT_DESK,
        )
        self.assertTrue(user.is_front_desk)
        self.assertFalse(user.is_triage_nurse)

    def test_is_triage_nurse_property(self):
        user = User.objects.create_user(
            username='tn1', password='pass', role=User.Role.TRIAGE_NURSE,
        )
        self.assertTrue(user.is_triage_nurse)
        self.assertFalse(user.is_provider)

    def test_is_provider_property(self):
        user = User.objects.create_user(
            username='pr1', password='pass', role=User.Role.PROVIDER,
        )
        self.assertTrue(user.is_provider)
        self.assertFalse(user.is_diagnostic_staff)

    def test_is_diagnostic_staff_property(self):
        user = User.objects.create_user(
            username='ds1', password='pass', role=User.Role.DIAGNOSTIC_STAFF,
        )
        self.assertTrue(user.is_diagnostic_staff)
        self.assertFalse(user.is_admin_role)


# ============================================================
# Registration is removed
# ============================================================

class RegistrationRemovedTests(TestCase):
    """Public self-registration no longer exists for the clinic system."""

    def test_register_url_returns_404(self):
        response = self.client.get('/accounts/register/')
        self.assertEqual(response.status_code, 404)

    def test_anonymous_post_cannot_create_user(self):
        user_count = User.objects.count()
        response = self.client.post('/accounts/register/', {
            'username': 'intruder',
            'role': User.Role.ADMIN,
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
        })
        self.assertEqual(response.status_code, 404)
        self.assertEqual(User.objects.count(), user_count)
        self.assertFalse(User.objects.filter(username='intruder').exists())


# ============================================================
# Login / logout
# ============================================================

class LoginViewTests(TestCase):
    """Tests for the login view."""

    def setUp(self):
        self.client = Client()
        self.login_url = reverse('accounts:login')
        self.user = User.objects.create_user(
            username='testlogin',
            password='TestPass123!',
            role=User.Role.FRONT_DESK,
        )

    def test_login_page_loads(self):
        response = self.client.get(self.login_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/login.html')

    def test_login_page_contains_form(self):
        response = self.client.get(self.login_url)
        self.assertContains(response, '<form')

    def test_user_can_login_with_valid_credentials(self):
        response = self.client.post(self.login_url, {
            'username': 'testlogin',
            'password': 'TestPass123!',
        })
        # Should redirect to the landing page
        self.assertRedirects(response, reverse('home'))

    def test_login_with_wrong_password_fails(self):
        response = self.client.post(self.login_url, {
            'username': 'testlogin',
            'password': 'WrongPassword!',
        })
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/login.html')

    def test_authenticated_user_redirected_away_from_login(self):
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
        self.client.force_login(self.user)
        response = self.client.get(self.logout_url)
        self.assertRedirects(response, reverse('accounts:login'))

    def test_user_is_logged_out_after_logout_view(self):
        self.client.force_login(self.user)
        self.client.get(self.logout_url)
        # Try accessing a protected page — should be redirected to login
        response = self.client.get(reverse('audit:audit_log_list'))
        self.assertEqual(response.status_code, 302)


# ============================================================
# Home page access
# ============================================================

class ClinicRoleHomeAccessTests(TestCase):
    """Authenticated clinic users get the landing page; anonymous users do not."""

    def test_front_desk_user_visiting_home_gets_landing_page(self):
        user = User.objects.create_user(
            username='clinic_front_desk', password='pass123',
            role=User.Role.FRONT_DESK,
        )
        self.client.force_login(user)

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/home.html')
        self.assertIn('_auth_user_id', self.client.session)

    def test_anonymous_user_is_redirected_from_home_to_login(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)
