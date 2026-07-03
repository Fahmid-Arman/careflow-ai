from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient, APITestCase

User = get_user_model()


class HealthEndpointTests(APITestCase):
    """Tests for the public health endpoint."""

    def setUp(self):
        self.url = reverse('api:health')

    def test_health_is_public_and_returns_ok(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'ok')
        self.assertEqual(response.data['service'], 'careflow-ai')


class CurrentUserEndpointTests(APITestCase):
    """Tests for the authenticated current-user endpoint."""

    def setUp(self):
        self.url = reverse('api:current_user')

    def test_anonymous_user_is_denied(self):
        response = self.client.get(self.url)
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_returns_profile_for_every_role(self):
        for role_value, role_label in User.Role.choices:
            username = f'user_{role_value.lower()}'
            user = User.objects.create_user(
                username=username,
                password='pass123',
                role=role_value,
            )
            client = APIClient()
            client.force_authenticate(user=user)

            response = client.get(self.url)

            self.assertEqual(
                response.status_code, status.HTTP_200_OK,
                msg=f'Role {role_value} should receive HTTP 200.',
            )
            self.assertEqual(response.data['id'], user.id)
            self.assertEqual(response.data['username'], username)
            self.assertEqual(response.data['role'], role_value)
            self.assertEqual(response.data['role_display'], role_label)


class AuthApiTests(APITestCase):
    """Tests for the session auth endpoints used by the SPA."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='auth_staff', password='StrongPass123!',
            role=User.Role.FRONT_DESK,
        )
        self.csrf_url = reverse('api:auth_csrf')
        self.login_url = reverse('api:auth_login')
        self.logout_url = reverse('api:auth_logout')
        self.me_url = reverse('api:current_user')

    def test_csrf_endpoint_sets_cookie(self):
        response = self.client.get(self.csrf_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('csrftoken', response.cookies)
        self.assertEqual(response.data['detail'], 'CSRF cookie set')

    def test_login_success_returns_role_and_creates_session(self):
        response = self.client.post(self.login_url, {
            'username': 'auth_staff', 'password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], 'auth_staff')
        self.assertEqual(response.data['role'], User.Role.FRONT_DESK)
        # The session now authenticates subsequent requests.
        self.assertEqual(self.client.get(self.me_url).status_code,
                         status.HTTP_200_OK)

    def test_login_failure_returns_400(self):
        response = self.client.post(self.login_url, {
            'username': 'auth_staff', 'password': 'WrongPassword!',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(self.me_url).status_code,
                         status.HTTP_403_FORBIDDEN)

    def test_login_missing_fields_returns_400(self):
        response = self.client.post(self.login_url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_ends_session(self):
        self.client.post(self.login_url, {
            'username': 'auth_staff', 'password': 'StrongPass123!',
        }, format='json')
        response = self.client.post(self.logout_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get(self.me_url).status_code,
                         status.HTTP_403_FORBIDDEN)

    def test_login_requires_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)
        response = client.post(self.login_url, {
            'username': 'auth_staff', 'password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
