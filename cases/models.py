from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class SupportRequest(models.Model):
    """
    Represents a student's request for support.
    A student submits this form to begin the support process.
    Status starts as PENDING. A Support Officer will later assign it to an Advisor.
    """

    # ----------------------------------------------------------------
    # Request type choices
    # ----------------------------------------------------------------
    class RequestType(models.TextChoices):
        ACADEMIC  = 'ACADEMIC',  'Academic'
        PERSONAL  = 'PERSONAL',  'Personal'
        FINANCIAL = 'FINANCIAL', 'Financial'
        HEALTH    = 'HEALTH',    'Health'
        OTHER     = 'OTHER',     'Other'

    # ----------------------------------------------------------------
    # Status choices
    # ----------------------------------------------------------------
    class Status(models.TextChoices):
        PENDING     = 'PENDING',     'Pending'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        RESOLVED    = 'RESOLVED',    'Resolved'
        CLOSED      = 'CLOSED',      'Closed'

    # ----------------------------------------------------------------
    # Fields
    # ----------------------------------------------------------------
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='support_requests',
        help_text='The student who submitted this request.',
    )

    request_type = models.CharField(
        max_length=20,
        choices=RequestType.choices,
        help_text='The category of support being requested.',
    )

    subject = models.CharField(
        max_length=200,
        help_text='A short title that summarises the request.',
    )

    description = models.TextField(
        help_text='A detailed explanation of the issue or need.',
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        help_text='Current status of this support request.',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # ----------------------------------------------------------------
    # Validation
    # ----------------------------------------------------------------
    def clean(self):
        """
        Ensure that only users with the STUDENT role can be saved as the
        student on a support request. Also check subject and description
        are not blank (belt-and-suspenders alongside form validation).
        """
        errors = {}

        # Role check — only run if the student FK is already set
        if self.student_id:
            if hasattr(self.student, 'role') and self.student.role != 'STUDENT':
                errors['student'] = (
                    'Only users with the Student role can submit support requests.'
                )

        if not self.subject or not self.subject.strip():
            errors['subject'] = 'Subject must not be empty.'

        if not self.description or not self.description.strip():
            errors['description'] = 'Description must not be empty.'

        if errors:
            raise ValidationError(errors)

    # ----------------------------------------------------------------
    # String representation
    # ----------------------------------------------------------------
    def __str__(self):
        return f'{self.subject} — {self.student.username}'

    class Meta:
        verbose_name = 'Support Request'
        verbose_name_plural = 'Support Requests'
        ordering = ['-created_at']   # newest first
