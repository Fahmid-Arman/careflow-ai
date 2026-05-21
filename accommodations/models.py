from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class AccommodationRequest(models.Model):
    """
    Represents a student's request for an academic accommodation.
    Starts as SUBMITTED. Reviewed and approved/rejected in a future commit.
    """

    class AccommodationType(models.TextChoices):
        DEADLINE_EXTENSION       = 'DEADLINE_EXTENSION',       'Deadline Extension'
        EXAM_SUPPORT             = 'EXAM_SUPPORT',             'Exam Support'
        ATTENDANCE_CONSIDERATION = 'ATTENDANCE_CONSIDERATION', 'Attendance Consideration'
        ACCESSIBILITY_SUPPORT    = 'ACCESSIBILITY_SUPPORT',    'Accessibility Support'
        OTHER                    = 'OTHER',                    'Other'

    class Status(models.TextChoices):
        SUBMITTED    = 'SUBMITTED',    'Submitted'
        UNDER_REVIEW = 'UNDER_REVIEW', 'Under Review'
        APPROVED     = 'APPROVED',     'Approved'
        REJECTED     = 'REJECTED',     'Rejected'

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='accommodation_requests',
        help_text='The student submitting this accommodation request.',
    )
    accommodation_type = models.CharField(
        max_length=30,
        choices=AccommodationType.choices,
        help_text='Type of accommodation being requested.',
    )
    reason = models.CharField(
        max_length=250,
        help_text='A brief reason for the accommodation request.',
    )
    supporting_info = models.TextField(
        help_text='Additional details, context, or evidence supporting this request.',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SUBMITTED,
        help_text='Current status of this accommodation request.',
    )
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    # ----------------------------------------------------------------
    # Validation
    # ----------------------------------------------------------------
    def clean(self):
        errors = {}

        # Student must have STUDENT role
        if self.student_id and hasattr(self.student, 'role'):
            if self.student.role != 'STUDENT':
                errors['student'] = (
                    'Only users with the Student role can submit accommodation requests.'
                )

        # Reason must not be blank
        if not self.reason or not self.reason.strip():
            errors['reason'] = 'Reason must not be empty.'

        # Supporting info must not be blank
        if not self.supporting_info or not self.supporting_info.strip():
            errors['supporting_info'] = 'Supporting information must not be empty.'

        # New requests must start as SUBMITTED
        if not self.pk and self.status != self.Status.SUBMITTED:
            errors['status'] = (
                'New accommodation requests must have SUBMITTED status.'
            )

        if errors:
            raise ValidationError(errors)

    # ----------------------------------------------------------------
    # String representation
    # ----------------------------------------------------------------
    def __str__(self):
        return (
            f'{self.student.username} — '
            f'{self.get_accommodation_type_display()} — '
            f'{self.get_status_display()}'
        )

    class Meta:
        verbose_name = 'Accommodation Request'
        verbose_name_plural = 'Accommodation Requests'
        ordering = ['-submitted_at']
