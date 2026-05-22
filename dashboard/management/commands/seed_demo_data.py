from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from students.models import StudentProfile
from cases.models import SupportRequest, CaseAssignment
from appointments.models import Appointment
from accommodations.models import AccommodationRequest, ApprovalRecord
from audit.utils import log_action

class Command(BaseCommand):
    help = 'Seeds the database with demo users and sample workflow data.'

    def handle(self, *args, **options):
        self.stdout.write('Starting demo data generation...')

        password = 'DemoPass123!'

        # 1. Create Users
        student_demo, created = User.objects.get_or_create(username='student_demo', defaults={
            'email': 'student.demo@unicareflow.local',
            'role': User.Role.STUDENT,
            'first_name': 'Student',
            'last_name': 'Demo'
        })
        if created:
            student_demo.set_password(password)
            student_demo.save()

        officer_demo, created = User.objects.get_or_create(username='officer_demo', defaults={
            'email': 'officer.demo@unicareflow.local',
            'role': User.Role.SUPPORT_OFFICER,
            'first_name': 'Officer',
            'last_name': 'Demo'
        })
        if created:
            officer_demo.set_password(password)
            officer_demo.save()

        advisor_demo, created = User.objects.get_or_create(username='advisor_demo', defaults={
            'email': 'advisor.demo@unicareflow.local',
            'role': User.Role.ADVISOR,
            'first_name': 'Advisor',
            'last_name': 'Demo'
        })
        if created:
            advisor_demo.set_password(password)
            advisor_demo.save()

        reviewer_demo, created = User.objects.get_or_create(username='reviewer_demo', defaults={
            'email': 'reviewer.demo@unicareflow.local',
            'role': User.Role.REVIEWER,
            'first_name': 'Reviewer',
            'last_name': 'Demo'
        })
        if created:
            reviewer_demo.set_password(password)
            reviewer_demo.save()

        admin_demo, created = User.objects.get_or_create(username='admin_demo', defaults={
            'email': 'admin.demo@unicareflow.local',
            'role': User.Role.ADMIN,
            'first_name': 'Admin',
            'last_name': 'Demo',
            'is_staff': True,
            'is_superuser': True
        })
        if created:
            admin_demo.set_password(password)
            admin_demo.save()

        self.stdout.write('Demo users created/verified.')

        # 2. StudentProfile
        StudentProfile.objects.update_or_create(
            user=student_demo,
            defaults={
                'student_id': '23200001',
                'department': 'Computer Science',
                'year_of_study': 4,
                'phone_number': '01300000000',
                'emergency_contact': '01700000000',
                'address': 'Badda Link Road, Dhaka'
            }
        )

        # 3. SupportRequests
        pending_req, created = SupportRequest.objects.get_or_create(
            student=student_demo,
            subject='Need academic advising support',
            defaults={
                'request_type': 'ACADEMIC',
                'description': 'I need guidance on course planning and academic workload.',
                'status': 'PENDING'
            }
        )
        if created:
            log_action(
                actor=student_demo,
                action='SUPPORT_REQUEST_SUBMITTED',
                target=pending_req,
                description='Demo student submitted support request.'
            )

        assigned_req, created = SupportRequest.objects.get_or_create(
            student=student_demo,
            subject='Need counseling follow-up',
            defaults={
                'request_type': 'PERSONAL',
                'description': 'I would like to speak with an advisor about personal stress and study balance.',
                'status': 'IN_PROGRESS' # Initially PENDING then IN_PROGRESS
            }
        )
        if created:
            assigned_req.status = 'IN_PROGRESS'
            assigned_req.save()
            log_action(
                actor=student_demo,
                action='SUPPORT_REQUEST_SUBMITTED',
                target=assigned_req,
                description='Demo student submitted support request.'
            )

        # 4. CaseAssignment
        case_assignment, created = CaseAssignment.objects.get_or_create(
            support_request=assigned_req,
            defaults={
                'assigned_to': advisor_demo,
                'assigned_by': officer_demo,
                'notes': 'Assigned to advisor for follow-up appointment.'
            }
        )
        if created:
            log_action(
                actor=officer_demo,
                action='CASE_ASSIGNED',
                target=case_assignment,
                description='Demo officer assigned case.'
            )

        # 5. Appointment
        tomorrow = timezone.localdate() + timedelta(days=1)
        appt, created = Appointment.objects.get_or_create(
            case_assignment=case_assignment,
            student=student_demo,
            advisor=advisor_demo,
            scheduled_date=tomorrow,
            defaults={
                'scheduled_time': '10:30',
                'location': 'Student Support Office, Room 202',
                'status': 'SCHEDULED',
                'notes': 'Initial advising session.'
            }
        )
        if created:
            log_action(
                actor=advisor_demo,
                action='APPOINTMENT_SCHEDULED',
                target=appt,
                description='Demo advisor scheduled appointment.'
            )

        # 6. AccommodationRequests
        acc_pending, created = AccommodationRequest.objects.get_or_create(
            student=student_demo,
            reason='Need deadline extension for coursework',
            defaults={
                'accommodation_type': 'DEADLINE_EXTENSION',
                'supporting_info': 'I am requesting additional time due to academic pressure and overlapping deadlines.',
                'status': 'SUBMITTED'
            }
        )
        if created:
            log_action(
                actor=student_demo,
                action='ACCOMMODATION_REQUEST_SUBMITTED',
                target=acc_pending,
                description='Demo student submitted accommodation request.'
            )

        acc_approved, created = AccommodationRequest.objects.get_or_create(
            student=student_demo,
            reason='Need exam support arrangement',
            defaults={
                'accommodation_type': 'EXAM_SUPPORT',
                'supporting_info': 'I am requesting support during exam week due to documented personal difficulty.',
                'status': 'APPROVED'
            }
        )
        if created:
            log_action(
                actor=student_demo,
                action='ACCOMMODATION_REQUEST_SUBMITTED',
                target=acc_approved,
                description='Demo student submitted accommodation request.'
            )

        # 7. ApprovalRecord
        appr_rec, created = ApprovalRecord.objects.get_or_create(
            accommodation_request=acc_approved,
            defaults={
                'reviewed_by': reviewer_demo,
                'decision': 'APPROVED',
                'decision_note': 'Approved for limited exam support after review.'
            }
        )
        if created:
            log_action(
                actor=reviewer_demo,
                action='ACCOMMODATION_REQUEST_APPROVED',
                target=acc_approved,
                description='Demo reviewer approved accommodation.'
            )

        # General System log
        log_action(
            actor=admin_demo,
            action='DEMO_DATA_CREATED',
            description='System generated demo data successfully.'
        )

        self.stdout.write(self.style.SUCCESS('Successfully seeded demo data!'))
        self.stdout.write('---')
        self.stdout.write('Demo credentials (Password for all: DemoPass123!):')
        self.stdout.write('Student:  student_demo')
        self.stdout.write('Officer:  officer_demo')
        self.stdout.write('Advisor:  advisor_demo')
        self.stdout.write('Reviewer: reviewer_demo')
        self.stdout.write('Admin:    admin_demo')
        self.stdout.write('---')
