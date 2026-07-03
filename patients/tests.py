from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from patients.models import Patient
from patients.services import PatientService

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def make_user(username='desk_user', role=None, password='pass123'):
    role = role or User.Role.FRONT_DESK
    return User.objects.create_user(username=username, password=password, role=role)


def make_patient(patient_code='CFP-000001', full_name='Synthetic Patient', age=30, **kwargs):
    return Patient.objects.create(
        patient_code=patient_code, full_name=full_name, age=age, **kwargs,
    )


# ============================================================
# Patient model
# ============================================================

class PatientModelTests(TestCase):

    def test_can_create_valid_synthetic_patient(self):
        patient = make_patient()
        self.assertTrue(patient.is_synthetic)
        self.assertFalse(patient.risk_flag)
        self.assertEqual(patient.sex, Patient.Sex.UNSPECIFIED)

    def test_patient_code_uniqueness_is_enforced(self):
        make_patient(patient_code='CFP-000001')
        with self.assertRaises(IntegrityError):
            Patient.objects.create(
                patient_code='CFP-000001', full_name='Duplicate', age=25,
            )

    def test_age_must_be_positive(self):
        patient = Patient(patient_code='CFP-000002', full_name='Zero Age', age=0)
        with self.assertRaises(ValidationError):
            patient.full_clean()

    def test_full_name_cannot_be_blank(self):
        patient = Patient(patient_code='CFP-000003', full_name='   ', age=30)
        with self.assertRaises(ValidationError):
            patient.full_clean()

    def test_is_synthetic_cannot_be_false(self):
        patient = Patient(
            patient_code='CFP-000004', full_name='Non Synthetic', age=30,
            is_synthetic=False,
        )
        with self.assertRaises(ValidationError):
            patient.full_clean()

    def test_str_is_useful(self):
        patient = make_patient(patient_code='CFP-000009', full_name='Rahim Uddin')
        self.assertIn('CFP-000009', str(patient))
        self.assertIn('Rahim Uddin', str(patient))

    def test_default_ordering_newest_first(self):
        older = make_patient(patient_code='CFP-000001', full_name='Older')
        newer = make_patient(patient_code='CFP-000002', full_name='Newer')
        # Pin timestamps so ordering is deterministic regardless of run speed.
        now = timezone.now()
        Patient.objects.filter(pk=older.pk).update(created_at=now - timedelta(minutes=5))
        Patient.objects.filter(pk=newer.pk).update(created_at=now)
        patients = list(Patient.objects.all())
        self.assertEqual(patients[0], newer)
        self.assertEqual(patients[-1], older)


# ============================================================
# PatientService
# ============================================================

class PatientServiceTests(TestCase):

    def test_generate_patient_code_empty_table(self):
        self.assertEqual(PatientService.generate_patient_code(), 'CFP-000001')

    def test_generate_patient_code_with_existing(self):
        make_patient(patient_code='CFP-000001')
        make_patient(patient_code='CFP-000002')
        self.assertEqual(PatientService.generate_patient_code(), 'CFP-000003')

    def test_create_patient_creates_valid_synthetic_patient(self):
        patient = PatientService.create_patient(
            full_name='Karim Ahmed', age=40, sex=Patient.Sex.MALE,
        )
        self.assertIsInstance(patient, Patient)
        self.assertIsNotNone(patient.pk)
        self.assertEqual(patient.full_name, 'Karim Ahmed')
        self.assertTrue(patient.is_synthetic)

    def test_create_patient_generates_code_automatically(self):
        first = PatientService.create_patient(full_name='Karim', age=40)
        second = PatientService.create_patient(full_name='Rahim', age=41)
        self.assertEqual(first.patient_code, 'CFP-000001')
        self.assertEqual(second.patient_code, 'CFP-000002')

    def test_create_patient_forces_is_synthetic_true(self):
        patient = PatientService.create_patient(full_name='Karim', age=40)
        self.assertTrue(patient.is_synthetic)

    def test_create_patient_runs_validation_before_saving(self):
        with self.assertRaises(ValidationError):
            PatientService.create_patient(full_name='   ', age=40)
        self.assertEqual(Patient.objects.count(), 0)

    def test_create_patient_rejects_non_positive_age(self):
        with self.assertRaises(ValidationError):
            PatientService.create_patient(full_name='Karim', age=0)
        self.assertEqual(Patient.objects.count(), 0)

    def test_create_patient_allows_created_by_null(self):
        patient = PatientService.create_patient(full_name='Karim', age=40, created_by=None)
        self.assertIsNone(patient.created_by)

    def test_create_patient_allows_created_by_real_user(self):
        staff = make_user('frontdesk_staff')
        patient = PatientService.create_patient(full_name='Karim', age=40, created_by=staff)
        self.assertEqual(patient.created_by, staff)


# ============================================================
# Migration state
# ============================================================

class MigrationStateTests(TestCase):

    def test_no_missing_patients_migrations(self):
        out = StringIO()
        try:
            call_command(
                'makemigrations', 'patients',
                check=True, dry_run=True, stdout=out, stderr=out,
            )
        except SystemExit as exc:
            if exc.code not in (0, None):
                self.fail('patients has missing migrations:\n' + out.getvalue())


# ============================================================
# Patient API
# ============================================================

from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from visits.models import PatientVisit


class PatientApiTests(TestCase):
    """Tests for the patient list/create/detail endpoints."""

    def setUp(self):
        self.amina = make_patient(patient_code='CFP-000001',
                                  full_name='Amina Test', age=34)
        self.rahim = make_patient(patient_code='CFP-000002',
                                  full_name='Rahim Test', age=45)
        self.list_url = reverse('api:patients')

    def as_role(self, role, suffix):
        user = User.objects.create_user(
            username=f'pat_api_{suffix}', password='pass123', role=role,
        )
        client = APIClient()
        client.force_authenticate(user=user)
        return client, user

    def create_payload(self, **overrides):
        payload = {
            'full_name': 'Nusrat Test', 'age': 29,
            'sex': Patient.Sex.FEMALE, 'phone': '01000000099',
            'risk_flag': True, 'notes': 'Front-desk intake note.',
        }
        payload.update(overrides)
        return payload

    def test_list_returns_paginated_patients(self):
        client, _ = self.as_role(User.Role.TRIAGE_NURSE, 'lister')
        response = client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)
        self.assertIn('results', response.data)

    def test_search_by_name(self):
        client, _ = self.as_role(User.Role.FRONT_DESK, 'searcher_name')
        response = client.get(self.list_url, {'q': 'amina'})
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['full_name'], 'Amina Test')

    def test_search_by_patient_code(self):
        client, _ = self.as_role(User.Role.FRONT_DESK, 'searcher_code')
        response = client.get(self.list_url, {'q': '000002'})
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['patient_code'],
                         'CFP-000002')

    def test_front_desk_can_create_patient(self):
        client, user = self.as_role(User.Role.FRONT_DESK, 'creator_fd')
        response = client.post(self.list_url, self.create_payload(),
                               format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['patient_code'].startswith('CFP-'))
        self.assertTrue(response.data['is_synthetic'])
        patient = Patient.objects.get(pk=response.data['id'])
        self.assertEqual(patient.created_by, user)

    def test_admin_can_create_patient(self):
        client, _ = self.as_role(User.Role.ADMIN, 'creator_admin')
        response = client.post(self.list_url, self.create_payload(
            full_name='Hasan Test'), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_other_clinic_roles_cannot_create(self):
        for index, role in enumerate((User.Role.TRIAGE_NURSE,
                                      User.Role.PROVIDER,
                                      User.Role.DIAGNOSTIC_STAFF)):
            client, _ = self.as_role(role, f'denied_{index}')
            response = client.post(self.list_url, self.create_payload(),
                                   format='json')
            self.assertEqual(response.status_code,
                             status.HTTP_403_FORBIDDEN,
                             msg=f'{role} should not create patients.')

    def test_anonymous_denied(self):
        client = APIClient()
        self.assertIn(client.get(self.list_url).status_code,
                      (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))
        response = client.post(self.list_url, self.create_payload(),
                               format='json')
        self.assertIn(response.status_code,
                      (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_blank_name_returns_400(self):
        client, _ = self.as_role(User.Role.FRONT_DESK, 'invalid_name')
        response = client.post(self.list_url, self.create_payload(
            full_name='   '), format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_zero_age_returns_400(self):
        client, _ = self.as_role(User.Role.FRONT_DESK, 'invalid_age')
        response = client.post(self.list_url, self.create_payload(age=0),
                               format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_detail_includes_visits(self):
        visit = PatientVisit.objects.create(
            visit_code='CFV-000001', patient=self.amina,
            visit_type=PatientVisit.VisitType.WALK_IN,
            chief_complaint_text='Operational intake note',
        )
        client, _ = self.as_role(User.Role.PROVIDER, 'detail_reader')
        response = client.get(reverse('api:patient_detail',
                                      args=[self.amina.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['visits']), 1)
        row = response.data['visits'][0]
        self.assertEqual(row['visit_code'], visit.visit_code)
        self.assertIsNone(row['service_lane_code'])
        self.assertIn('notes', response.data)

    def test_detail_unknown_patient_returns_404(self):
        client, _ = self.as_role(User.Role.FRONT_DESK, 'detail_404')
        response = client.get(reverse('api:patient_detail', args=[99999]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
