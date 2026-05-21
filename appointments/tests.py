from datetime import date, time, timedelta

from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from cases.models import CaseAssignment, SupportRequest
from .models import Appointment

# ---------------------------------------------------------------------------
# Shared date helpers
# ---------------------------------------------------------------------------
TOMORROW  = date.today() + timedelta(days=1)
YESTERDAY = date.today() - timedelta(days=1)
APPT_TIME = time(10, 0)   # 10:00 AM


# ---------------------------------------------------------------------------
# Shared fixture helpers
# ---------------------------------------------------------------------------
def make_user(username, role, password='pass123'):
    return User.objects.create_user(username=username, password=password, role=role)


def make_support_request(student, subject='Test Request'):
    return SupportRequest.objects.create(
        student=student, request_type='ACADEMIC',
        subject=subject, description='Test description.',
    )


def make_assignment(support_request, advisor, officer):
    assignment = CaseAssignment.objects.create(
        support_request=support_request,
        assigned_to=advisor,
        assigned_by=officer,
    )
    support_request.status = SupportRequest.Status.IN_PROGRESS
    support_request.save()
    return assignment


def make_appointment(case_assignment, student, advisor, appt_date=None, appt_time=None):
    """Creates and saves a valid Appointment."""
    return Appointment.objects.create(
        case_assignment=case_assignment,
        student=student,
        advisor=advisor,
        scheduled_date=appt_date or TOMORROW,
        scheduled_time=appt_time or APPT_TIME,
        location='Room 101',
    )


# ============================================================
# Model Tests
# ============================================================

class AppointmentModelTests(TestCase):

    def setUp(self):
        self.student  = make_user('m_student', User.Role.STUDENT)
        self.advisor  = make_user('m_advisor', User.Role.ADVISOR)
        self.officer  = make_user('m_officer', User.Role.SUPPORT_OFFICER)
        self.advisor2 = make_user('m_advisor2', User.Role.ADVISOR)
        self.student2 = make_user('m_student2', User.Role.STUDENT)

        self.req     = make_support_request(self.student)
        self.assign  = make_assignment(self.req, self.advisor, self.officer)

    def test_valid_appointment_can_be_created(self):
        appt = make_appointment(self.assign, self.student, self.advisor)
        self.assertIn(self.student.username, str(appt))
        self.assertIn(self.advisor.username, str(appt))

    def test_default_status_is_scheduled(self):
        appt = make_appointment(self.assign, self.student, self.advisor)
        self.assertEqual(appt.status, Appointment.Status.SCHEDULED)

    def test_advisor_must_be_assigned_advisor(self):
        from django.core.exceptions import ValidationError
        appt = Appointment(
            case_assignment=self.assign,
            student=self.student,
            advisor=self.advisor2,   # wrong advisor!
            scheduled_date=TOMORROW,
            scheduled_time=APPT_TIME,
            location='Room 101',
        )
        with self.assertRaises(ValidationError):
            appt.full_clean()

    def test_student_must_match_case_student(self):
        from django.core.exceptions import ValidationError
        appt = Appointment(
            case_assignment=self.assign,
            student=self.student2,   # wrong student!
            advisor=self.advisor,
            scheduled_date=TOMORROW,
            scheduled_time=APPT_TIME,
            location='Room 101',
        )
        with self.assertRaises(ValidationError):
            appt.full_clean()

    def test_cannot_schedule_in_the_past(self):
        from django.core.exceptions import ValidationError
        appt = Appointment(
            case_assignment=self.assign,
            student=self.student,
            advisor=self.advisor,
            scheduled_date=YESTERDAY,
            scheduled_time=APPT_TIME,
            location='Room 101',
        )
        with self.assertRaises(ValidationError):
            appt.full_clean()

    def test_advisor_time_conflict_raises_error(self):
        """Two SCHEDULED appointments for the same advisor at the same date/time."""
        from django.core.exceptions import ValidationError
        # First appointment
        make_appointment(self.assign, self.student, self.advisor, TOMORROW, time(14, 0))

        # Second case/student for the same advisor
        req2    = make_support_request(self.student2, 'Second request')
        assign2 = make_assignment(req2, self.advisor, self.officer)
        appt2 = Appointment(
            case_assignment=assign2,
            student=self.student2,
            advisor=self.advisor,
            scheduled_date=TOMORROW,
            scheduled_time=time(14, 0),  # CONFLICT!
            location='Room 202',
        )
        with self.assertRaises(ValidationError):
            appt2.full_clean()

    def test_student_time_conflict_raises_error(self):
        """Two SCHEDULED appointments for the same student at the same date/time."""
        from django.core.exceptions import ValidationError
        # First appointment
        make_appointment(self.assign, self.student, self.advisor, TOMORROW, time(15, 0))

        # Same student, different advisor, different case
        req2    = make_support_request(self.student, 'Second req same student')
        assign2 = make_assignment(req2, self.advisor2, self.officer)
        appt2 = Appointment(
            case_assignment=assign2,
            student=self.student,       # SAME student!
            advisor=self.advisor2,
            scheduled_date=TOMORROW,
            scheduled_time=time(15, 0), # CONFLICT!
            location='Room 303',
        )
        with self.assertRaises(ValidationError):
            appt2.full_clean()


# ============================================================
# Schedule Appointment View Tests
# ============================================================

class ScheduleAppointmentViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('sv_student', User.Role.STUDENT)
        self.advisor  = make_user('sv_advisor', User.Role.ADVISOR)
        self.advisor2 = make_user('sv_advisor2', User.Role.ADVISOR)
        self.officer  = make_user('sv_officer', User.Role.SUPPORT_OFFICER)

        req          = make_support_request(self.student)
        self.assign  = make_assignment(req, self.advisor, self.officer)
        self.url     = reverse('appointments:schedule_appointment',
                               args=[self.assign.pk])

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_can_access_schedule_form_for_own_case(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appointments/appointment_form.html')

    def test_student_cannot_access_schedule_form(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_support_officer_cannot_access_schedule_form(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_cannot_schedule_for_another_advisors_case(self):
        self.client.force_login(self.advisor2)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_can_create_appointment(self):
        self.client.force_login(self.advisor)
        response = self.client.post(self.url, {
            'scheduled_date': str(TOMORROW),
            'scheduled_time': '10:00',
            'location':       'Room 301',
            'notes':          '',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Appointment.objects.filter(
            case_assignment=self.assign, advisor=self.advisor
        ).exists())


# ============================================================
# My Appointments View Tests (Student)
# ============================================================

class MyAppointmentsViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('ma_student', User.Role.STUDENT)
        self.student2 = make_user('ma_student2', User.Role.STUDENT)
        self.advisor  = make_user('ma_advisor', User.Role.ADVISOR)
        self.officer  = make_user('ma_officer', User.Role.SUPPORT_OFFICER)
        self.advisor2 = make_user('ma_advisor2', User.Role.ADVISOR)

        req1          = make_support_request(self.student, 'Student1 req')
        assign1       = make_assignment(req1, self.advisor, self.officer)
        self.appt1    = make_appointment(assign1, self.student, self.advisor)

        req2          = make_support_request(self.student2, 'Student2 req')
        assign2       = make_assignment(req2, self.advisor2, self.officer)
        self.appt2    = make_appointment(assign2, self.student2, self.advisor2)

        self.url = reverse('appointments:my_appointments')

    def test_student_can_view_own_appointments(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appointments/my_appointments.html')

    def test_unauthenticated_user_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_non_student_cannot_access_my_appointments(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Appointment Detail View Tests
# ============================================================

class AppointmentDetailViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('ad_student', User.Role.STUDENT)
        self.student2 = make_user('ad_student2', User.Role.STUDENT)
        self.advisor  = make_user('ad_advisor', User.Role.ADVISOR)
        self.advisor2 = make_user('ad_advisor2', User.Role.ADVISOR)
        self.officer  = make_user('ad_officer', User.Role.SUPPORT_OFFICER)
        self.admin    = make_user('ad_admin',   User.Role.ADMIN)
        self.reviewer = make_user('ad_reviewer', User.Role.REVIEWER)

        req          = make_support_request(self.student)
        assign       = make_assignment(req, self.advisor, self.officer)
        self.appt    = make_appointment(assign, self.student, self.advisor)
        self.url     = reverse('appointments:appointment_detail', args=[self.appt.pk])

    def test_student_can_view_own_appointment(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_view_another_students_appointment(self):
        self.client.force_login(self.student2)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_can_view_own_appointment(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_advisor_cannot_view_another_advisors_appointment(self):
        self.client.force_login(self.advisor2)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_support_officer_can_view_any_appointment(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_admin_can_view_any_appointment(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_reviewer_cannot_view_appointment_detail(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Advisor Appointments View Tests
# ============================================================

class AdvisorAppointmentsViewTests(TestCase):

    def setUp(self):
        self.client  = Client()
        self.advisor = make_user('aa_advisor', User.Role.ADVISOR)
        self.student = make_user('aa_student', User.Role.STUDENT)
        self.officer = make_user('aa_officer', User.Role.SUPPORT_OFFICER)
        self.url     = reverse('appointments:advisor_appointments')

    def test_advisor_can_access_advisor_appointments(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appointments/advisor_appointments.html')

    def test_student_cannot_access_advisor_appointments(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# All Appointments View Tests
# ============================================================

class AllAppointmentsViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.officer  = make_user('al_officer', User.Role.SUPPORT_OFFICER)
        self.admin    = make_user('al_admin',   User.Role.ADMIN)
        self.advisor  = make_user('al_advisor', User.Role.ADVISOR)
        self.student  = make_user('al_student', User.Role.STUDENT)
        self.reviewer = make_user('al_reviewer', User.Role.REVIEWER)
        self.url      = reverse('appointments:all_appointments')

    def test_support_officer_can_view_all_appointments(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_admin_can_view_all_appointments(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_advisor_cannot_view_all_appointments(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_cannot_view_all_appointments(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
