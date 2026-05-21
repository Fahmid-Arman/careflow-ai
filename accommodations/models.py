from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class AccommodationRequest(models.Model):
    """
    Represents a student's request for an academic accommodation.
    Starts as SUBMITTED. A reviewer approves or rejects it.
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

        if self.student_id and hasattr(self.student, 'role'):
            if self.student.role != 'STUDENT':
                errors['student'] = (
                    'Only users with the Student role can submit accommodation requests.'
                )

        if not self.reason or not self.reason.strip():
            errors['reason'] = 'Reason must not be empty.'

        if not self.supporting_info or not self.supporting_info.strip():
            errors['supporting_info'] = 'Supporting information must not be empty.'

        if not self.pk and self.status != self.Status.SUBMITTED:
            errors['status'] = (
                'New accommodation requests must have SUBMITTED status.'
            )

        if errors:
            raise ValidationError(errors)

    # ----------------------------------------------------------------
    # Helper method
    # ----------------------------------------------------------------
    def can_be_reviewed(self):
        """Return True when the request is still open for review."""
        return self.status in (self.Status.SUBMITTED, self.Status.UNDER_REVIEW)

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


class ApprovalRecord(models.Model):
    """
    Stores the reviewer's decision on an AccommodationRequest.
    One request can only ever have one decision (OneToOneField).
    Creating this record also updates AccommodationRequest.status.
    """

    class Decision(models.TextChoices):
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    accommodation_request = models.OneToOneField(
        AccommodationRequest,
        on_delete=models.CASCADE,
        related_name='approval_record',
        help_text='The accommodation request being decided upon.',
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='approval_records',
        help_text='The Reviewer or Admin who made this decision.',
    )
    decision = models.CharField(
        max_length=10,
        choices=Decision.choices,
        help_text='Whether the request was approved or rejected.',
    )
    decision_note = models.TextField(
        help_text='Written explanation of the decision.',
    )
    decided_at = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    # ----------------------------------------------------------------
    # Validation
    # ----------------------------------------------------------------
    def clean(self):
        errors = {}

        # reviewed_by must be Reviewer or Admin
        if self.reviewed_by_id and hasattr(self.reviewed_by, 'role'):
            if self.reviewed_by.role not in ('REVIEWER', 'ADMIN'):
                errors['reviewed_by'] = (
                    'Only Reviewers or Admins can make approval decisions.'
                )

        # decision_note must not be blank
        if not self.decision_note or not self.decision_note.strip():
            errors['decision_note'] = 'A decision note is required.'

        if self.accommodation_request_id:
            req = self.accommodation_request

            # Cannot review an already decided request
            if req.status in (
                AccommodationRequest.Status.APPROVED,
                AccommodationRequest.Status.REJECTED,
            ):
                errors['accommodation_request'] = (
                    'Cannot review an accommodation request that is already '
                    'approved or rejected.'
                )

            # Cannot create a second approval record for the same request
            if not self.pk:
                if ApprovalRecord.objects.filter(
                    accommodation_request=self.accommodation_request
                ).exists():
                    errors['accommodation_request'] = (
                        'This accommodation request already has an approval record.'
                    )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f'{self.accommodation_request.student.username} — '
            f'{self.get_decision_display()} by {self.reviewed_by.username}'
        )

    class Meta:
        verbose_name = 'Approval Record'
        verbose_name_plural = 'Approval Records'
        ordering = ['-decided_at']
