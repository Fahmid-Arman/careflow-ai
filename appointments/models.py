from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Appointment(models.Model):
    """
    An appointment scheduled by an Advisor for a student whose case has been assigned.
    Prevents time conflicts for the same advisor or same student.
    """

    class Status(models.TextChoices):
        SCHEDULED  = 'SCHEDULED',  'Scheduled'
        COMPLETED  = 'COMPLETED',  'Completed'
        CANCELLED  = 'CANCELLED',  'Cancelled'

    # Use string reference to avoid circular import with cases app
    case_assignment = models.ForeignKey(
        'cases.CaseAssignment',
        on_delete=models.CASCADE,
        related_name='appointments',
        help_text='The case assignment this appointment is for.',
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='student_appointments',
        help_text='The student attending this appointment.',
    )
    advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='advisor_appointments',
        help_text='The advisor conducting this appointment.',
    )
    scheduled_date = models.DateField(
        help_text='Date of the appointment.',
    )
    scheduled_time = models.TimeField(
        help_text='Start time of the appointment.',
    )
    location = models.CharField(
        max_length=200,
        help_text='Location or meeting link for the appointment.',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED,
        help_text='Current status of the appointment.',
    )
    notes = models.TextField(
        blank=True,
        help_text='Optional notes from the advisor about this appointment.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    # ----------------------------------------------------------------
    # Validation
    # ----------------------------------------------------------------
    def clean(self):
        errors = {}

        # Student must have STUDENT role
        if self.student_id and hasattr(self.student, 'role'):
            if self.student.role != 'STUDENT':
                errors['student'] = 'The student field must be a user with the Student role.'

        # Advisor must have ADVISOR role
        if self.advisor_id and hasattr(self.advisor, 'role'):
            if self.advisor.role != 'ADVISOR':
                errors['advisor'] = 'The advisor field must be a user with the Advisor role.'

        # Advisor must be the assigned_to on this case
        if self.case_assignment_id and self.advisor_id:
            if self.case_assignment.assigned_to_id != self.advisor_id:
                errors['advisor'] = (
                    'Advisor must be the one assigned to this case.'
                )

        # Student must match case_assignment's support_request student
        if self.case_assignment_id and self.student_id:
            if self.case_assignment.support_request.student_id != self.student_id:
                errors['student'] = (
                    'Student must be the one who submitted this support request.'
                )

        # Scheduled date must not be in the past
        if self.scheduled_date and self.scheduled_date < date.today():
            errors['scheduled_date'] = 'Appointment date cannot be in the past.'

        # Location must not be blank
        if not self.location or not self.location.strip():
            errors['location'] = 'Location must not be empty.'

        # Check advisor time conflict (only for SCHEDULED status)
        if (self.advisor_id and self.scheduled_date
                and self.scheduled_time and not errors.get('scheduled_date')):
            advisor_conflict = Appointment.objects.filter(
                advisor_id=self.advisor_id,
                scheduled_date=self.scheduled_date,
                scheduled_time=self.scheduled_time,
                status=self.Status.SCHEDULED,
            ).exclude(pk=self.pk)
            if advisor_conflict.exists():
                errors['scheduled_time'] = (
                    'Appointment conflict: this advisor already has a '
                    'scheduled appointment at this date and time.'
                )

        # Check student time conflict (only for SCHEDULED status)
        if (self.student_id and self.scheduled_date
                and self.scheduled_time and not errors.get('scheduled_date')
                and not errors.get('scheduled_time')):
            student_conflict = Appointment.objects.filter(
                student_id=self.student_id,
                scheduled_date=self.scheduled_date,
                scheduled_time=self.scheduled_time,
                status=self.Status.SCHEDULED,
            ).exclude(pk=self.pk)
            if student_conflict.exists():
                errors['scheduled_time'] = (
                    'Appointment conflict: this student already has a '
                    'scheduled appointment at this date and time.'
                )

        if errors:
            raise ValidationError(errors)

    # ----------------------------------------------------------------
    # String representation
    # ----------------------------------------------------------------
    def __str__(self):
        return (
            f'Appointment for {self.student.username} '
            f'with {self.advisor.username} on {self.scheduled_date}'
        )

    class Meta:
        verbose_name = 'Appointment'
        verbose_name_plural = 'Appointments'
        ordering = ['-scheduled_date', '-scheduled_time']
