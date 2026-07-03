from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase

from catalog.models import Department, Provider, ServiceLane

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def make_user(username, role=User.Role.PROVIDER, password='pass123'):
    return User.objects.create_user(username=username, password=password, role=role)


def make_department(code='GENERAL_MED', name='General Medicine', **kwargs):
    return Department.objects.create(code=code, name=name, **kwargs)


def make_service_lane(code=ServiceLane.Code.GENERAL_CONSULTATION, name='General Consultation',
                      base_priority=45, base_service_minutes=10, **kwargs):
    return ServiceLane.objects.create(
        code=code, name=name, base_priority=base_priority,
        base_service_minutes=base_service_minutes, **kwargs,
    )


# ============================================================
# Department
# ============================================================

class DepartmentModelTests(TestCase):

    def test_can_create_valid_department(self):
        dept = make_department()
        self.assertEqual(dept.code, 'GENERAL_MED')
        self.assertTrue(dept.is_active)
        self.assertEqual(dept.base_service_minutes, 10)
        self.assertEqual(dept.parallel_capacity, 1)

    def test_code_uniqueness_is_enforced(self):
        make_department(code='EMERGENCY', name='Emergency Desk')
        with self.assertRaises(IntegrityError):
            Department.objects.create(code='EMERGENCY', name='Duplicate Desk')

    def test_base_service_minutes_must_be_positive(self):
        dept = Department(code='X_DEPT', name='X', base_service_minutes=0)
        with self.assertRaises(ValidationError):
            dept.full_clean()

    def test_parallel_capacity_must_be_positive(self):
        dept = Department(code='Y_DEPT', name='Y', parallel_capacity=0)
        with self.assertRaises(ValidationError):
            dept.full_clean()

    def test_str_is_useful(self):
        dept = make_department(code='DIAGNOSTICS', name='Diagnostics')
        self.assertIn('DIAGNOSTICS', str(dept))
        self.assertIn('Diagnostics', str(dept))

    def test_ordering_active_first_then_name(self):
        inactive = make_department(code='OLD', name='Aardvark Desk', is_active=False)
        active = make_department(code='NEW', name='Zenith Desk', is_active=True)
        departments = list(Department.objects.all())
        self.assertEqual(departments[0], active)
        self.assertEqual(departments[-1], inactive)


# ============================================================
# ServiceLane
# ============================================================

class ServiceLaneModelTests(TestCase):

    def test_can_create_valid_service_lane(self):
        lane = make_service_lane()
        self.assertEqual(lane.code, 'GENERAL_CONSULTATION')
        self.assertTrue(lane.is_active)
        self.assertFalse(lane.requires_diagnostic_flow)

    def test_required_service_lane_codes_exist_in_choices(self):
        expected = {
            'EMERGENCY_ATTENTION',
            'GENERAL_CONSULTATION',
            'FOLLOW_UP_VISIT',
            'DIAGNOSTIC_TEST',
            'REPORT_REVIEW',
            'MEDICATION_REFILL',
            'ADMIN_BILLING_HELP',
        }
        actual = {code for code, _ in ServiceLane.Code.choices}
        self.assertEqual(actual, expected)

    def test_code_uniqueness_is_enforced(self):
        make_service_lane(code=ServiceLane.Code.EMERGENCY_ATTENTION, name='Emergency',
                          base_priority=100, base_service_minutes=5)
        with self.assertRaises(IntegrityError):
            ServiceLane.objects.create(
                code=ServiceLane.Code.EMERGENCY_ATTENTION, name='Emergency Duplicate',
                base_priority=100, base_service_minutes=5,
            )

    def test_base_priority_must_be_positive(self):
        lane = ServiceLane(
            code=ServiceLane.Code.REPORT_REVIEW, name='Report Review',
            base_priority=0, base_service_minutes=5,
        )
        with self.assertRaises(ValidationError):
            lane.full_clean()

    def test_base_service_minutes_must_be_positive(self):
        lane = ServiceLane(
            code=ServiceLane.Code.REPORT_REVIEW, name='Report Review',
            base_priority=40, base_service_minutes=0,
        )
        with self.assertRaises(ValidationError):
            lane.full_clean()

    def test_requires_diagnostic_flow_can_be_set(self):
        lane = make_service_lane(
            code=ServiceLane.Code.DIAGNOSTIC_TEST, name='Diagnostic Test',
            base_priority=55, base_service_minutes=15, requires_diagnostic_flow=True,
        )
        self.assertTrue(lane.requires_diagnostic_flow)

    def test_ordering_favors_higher_priority(self):
        low = make_service_lane(
            code=ServiceLane.Code.ADMIN_BILLING_HELP, name='Admin/Billing Help',
            base_priority=20, base_service_minutes=5,
        )
        high = make_service_lane(
            code=ServiceLane.Code.EMERGENCY_ATTENTION, name='Emergency Attention',
            base_priority=100, base_service_minutes=5,
        )
        lanes = list(ServiceLane.objects.all())
        self.assertEqual(lanes[0], high)
        self.assertEqual(lanes[-1], low)

    def test_str_is_useful(self):
        lane = make_service_lane(
            code=ServiceLane.Code.FOLLOW_UP_VISIT, name='Follow-up Visit',
            base_priority=50, base_service_minutes=10,
        )
        self.assertIn('FOLLOW_UP_VISIT', str(lane))
        self.assertIn('Follow-up Visit', str(lane))


# ============================================================
# Provider
# ============================================================

class ProviderModelTests(TestCase):

    def setUp(self):
        self.dept = make_department()
        self.provider_user = make_user('prov_user', role=User.Role.PROVIDER)

    def test_can_create_valid_provider(self):
        provider = Provider(user=self.provider_user, department=self.dept, display_name='Dr. Rahman')
        provider.full_clean()  # should not raise
        provider.save()
        self.assertEqual(provider.department, self.dept)
        self.assertEqual(provider.average_consultation_minutes, 10)
        self.assertEqual(provider.max_daily_visits, 30)

    def test_rejects_front_desk_user(self):
        front_desk = make_user('prov_front_desk', role=User.Role.FRONT_DESK)
        provider = Provider(user=front_desk, department=self.dept)
        with self.assertRaises(ValidationError):
            provider.full_clean()

    def test_rejects_triage_nurse_user(self):
        nurse = make_user('prov_triage_nurse', role=User.Role.TRIAGE_NURSE)
        provider = Provider(user=nurse, department=self.dept)
        with self.assertRaises(ValidationError):
            provider.full_clean()

    def test_user_uniqueness_is_enforced(self):
        Provider.objects.create(user=self.provider_user, department=self.dept)
        with self.assertRaises(IntegrityError):
            Provider.objects.create(user=self.provider_user, department=self.dept)

    def test_average_consultation_minutes_must_be_positive(self):
        provider = Provider(
            user=self.provider_user, department=self.dept, average_consultation_minutes=0,
        )
        with self.assertRaises(ValidationError):
            provider.full_clean()

    def test_max_daily_visits_must_be_positive(self):
        provider = Provider(
            user=self.provider_user, department=self.dept, max_daily_visits=0,
        )
        with self.assertRaises(ValidationError):
            provider.full_clean()

    def test_str_is_useful(self):
        provider = Provider.objects.create(
            user=self.provider_user, department=self.dept, display_name='Dr. Rahman',
        )
        self.assertIn('Dr. Rahman', str(provider))
        self.assertIn(self.dept.code, str(provider))


# ============================================================
# Migration state
# ============================================================

class MigrationStateTests(TestCase):

    def test_no_missing_catalog_migrations(self):
        out = StringIO()
        try:
            call_command(
                'makemigrations', 'catalog',
                check=True, dry_run=True, stdout=out, stderr=out,
            )
        except SystemExit as exc:
            # Exit code 0 (or None) means no missing migrations.
            if exc.code not in (0, None):
                self.fail('catalog has missing migrations:\n' + out.getvalue())


# ============================================================
# Catalog list API
# ============================================================

from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient


class CatalogApiTests(TestCase):
    """Tests for the read-only catalog list endpoints."""

    def setUp(self):
        self.dept = make_department(code='GENERAL_MED', name='General Medicine',
                                    parallel_capacity=2)
        self.lane = make_service_lane(default_department=self.dept)
        self.provider = Provider.objects.create(
            user=make_user('cat_api_provider'), department=self.dept,
            display_name='Dr. Catalog',
        )
        self.urls = {
            'departments': reverse('api:departments'),
            'service_lanes': reverse('api:service_lanes'),
            'providers': reverse('api:providers'),
        }

    def as_role(self, role, suffix):
        user = User.objects.create_user(
            username=f'cat_api_{suffix}', password='pass123', role=role,
        )
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def test_anonymous_denied_on_all_lists(self):
        client = APIClient()
        for url in self.urls.values():
            self.assertIn(
                client.get(url).status_code,
                (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
            )

    def test_all_clinic_roles_allowed(self):
        for index, role in enumerate(User.Role.values):
            client = self.as_role(role, f'role_{index}')
            for url in self.urls.values():
                self.assertEqual(client.get(url).status_code,
                                 status.HTTP_200_OK)

    def test_departments_list_fields(self):
        client = self.as_role(User.Role.FRONT_DESK, 'dept_reader')
        response = client.get(self.urls['departments'])
        self.assertEqual(response.data['count'], 1)
        row = response.data['results'][0]
        self.assertEqual(row['code'], 'GENERAL_MED')
        self.assertEqual(row['parallel_capacity'], 2)
        self.assertTrue(row['is_active'])

    def test_service_lanes_include_default_department(self):
        client = self.as_role(User.Role.TRIAGE_NURSE, 'lane_reader')
        response = client.get(self.urls['service_lanes'])
        row = response.data['results'][0]
        self.assertEqual(row['code'], self.lane.code)
        self.assertEqual(row['default_department']['code'], 'GENERAL_MED')
        self.assertIn('requires_diagnostic_flow', row)

    def test_providers_include_department_and_user(self):
        client = self.as_role(User.Role.DIAGNOSTIC_STAFF, 'prov_reader')
        response = client.get(self.urls['providers'])
        row = response.data['results'][0]
        self.assertEqual(row['display_name'], 'Dr. Catalog')
        self.assertEqual(row['department']['code'], 'GENERAL_MED')
        self.assertEqual(row['user']['username'], 'cat_api_provider')
