from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from .models import AuditLog
from .utils import log_action


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def make_user(username, role, password='pass123'):
    return User.objects.create_user(username=username, password=password, role=role)


# ============================================================
# AuditLog Model / Utility Tests
# ============================================================

class AuditLogModelTests(TestCase):

    def setUp(self):
        self.actor = make_user('al_actor', User.Role.FRONT_DESK)

    def test_log_action_creates_audit_log_with_actor_and_target(self):
        """log_action() with a target stores model name and pk."""
        log = log_action(
            actor=self.actor,
            action='TEST_ACTION',
            target=self.actor,      # using User as a dummy target
            description='Test description.',
        )
        self.assertIsInstance(log, AuditLog)
        self.assertEqual(log.actor, self.actor)
        self.assertEqual(log.action, 'TEST_ACTION')
        self.assertEqual(log.target_model, 'User')
        self.assertEqual(log.target_id, self.actor.pk)
        self.assertEqual(log.description, 'Test description.')

    def test_log_action_works_with_target_none(self):
        """log_action() with no target stores empty model name and None pk."""
        log = log_action(
            actor=self.actor,
            action='SYSTEM_EVENT',
        )
        self.assertEqual(log.target_model, '')
        self.assertIsNone(log.target_id)

    def test_metadata_defaults_to_empty_dict(self):
        """When metadata is None (or not passed), AuditLog.metadata == {}."""
        log = log_action(actor=self.actor, action='NO_META')
        self.assertEqual(log.metadata, {})

    def test_metadata_stores_provided_dict(self):
        """Custom metadata dict is stored correctly."""
        log = log_action(
            actor=self.actor,
            action='WITH_META',
            metadata={'key': 'value', 'count': 3},
        )
        self.assertEqual(log.metadata['key'], 'value')
        self.assertEqual(log.metadata['count'], 3)

    def test_str_contains_action_and_target_info(self):
        """__str__ includes actor username, action, and target info."""
        log = log_action(
            actor=self.actor,
            action='TEST_STR',
            target=self.actor,
        )
        result = str(log)
        self.assertIn('TEST_STR', result)
        self.assertIn('User', result)

    def test_log_action_works_with_actor_none(self):
        """log_action() accepts actor=None (system-generated actions)."""
        log = log_action(actor=None, action='SYSTEM_BOOT')
        self.assertIsNone(log.actor)
        self.assertEqual(log.action, 'SYSTEM_BOOT')

    def test_ordering_is_newest_first(self):
        """AuditLog queryset is ordered newest first."""
        log1 = log_action(actor=self.actor, action='FIRST')
        log2 = log_action(actor=self.actor, action='SECOND')
        logs = list(AuditLog.objects.all())
        self.assertEqual(logs[0], log2)
        self.assertEqual(logs[1], log1)


# ============================================================
# Audit View Tests
# ============================================================

class AuditLogViewTests(TestCase):

    def setUp(self):
        self.client     = Client()
        self.admin      = make_user('av_admin',      User.Role.ADMIN)
        self.front_desk = make_user('av_front_desk', User.Role.FRONT_DESK)
        self.nurse      = make_user('av_nurse',      User.Role.TRIAGE_NURSE)
        self.provider   = make_user('av_provider',   User.Role.PROVIDER)
        self.diagnostic = make_user('av_diagnostic', User.Role.DIAGNOSTIC_STAFF)
        self.log        = log_action(actor=self.admin, action='TEST', description='Test log.')
        self.list_url   = reverse('audit:audit_log_list')
        self.detail_url = reverse('audit:audit_log_detail', args=[self.log.pk])

    def test_admin_can_access_audit_log_list(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'audit/audit_log_list.html')

    def test_admin_can_access_audit_log_detail(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'audit/audit_log_detail.html')

    def test_front_desk_cannot_access_audit_logs(self):
        self.client.force_login(self.front_desk)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 302)

    def test_triage_nurse_cannot_access_audit_logs(self):
        self.client.force_login(self.nurse)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 302)

    def test_provider_cannot_access_audit_logs(self):
        self.client.force_login(self.provider)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 302)

    def test_diagnostic_staff_cannot_access_audit_logs(self):
        self.client.force_login(self.diagnostic)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 302)
