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
