from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class SupportRequest(models.Model):
    """
    Represents a student's request for support.
    A student submits this form to begin the support process.
    Status starts as PENDING. A Support Officer will assign it to an Advisor.
    """

    class RequestType(models.TextChoices):
        ACADEMIC  = 'ACADEMIC',  'Academic'
        PERSONAL  = 'PERSONAL',  'Personal'
        FINANCIAL = 'FINANCIAL', 'Financial'
        HEALTH    = 'HEALTH',    'Health'
        OTHER     = 'OTHER',     'Other'

    class Status(models.TextChoices):
        PENDING     = 'PENDING',     'Pending'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        RESOLVED    = 'RESOLVED',    'Resolved'
        CLOSED      = 'CLOSED',      'Closed'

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

    def clean(self):
        errors = {}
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

    def __str__(self):
        return f'{self.subject} — {self.student.username}'

    class Meta:
        verbose_name = 'Support Request'
        verbose_name_plural = 'Support Requests'
        ordering = ['-created_at']


class CaseAssignment(models.Model):
    """
    Records the assignment of a SupportRequest to an Advisor.
    Created by a Support Officer or Admin.
    One SupportRequest can have at most one CaseAssignment (OneToOneField).
    When this is created, the SupportRequest status changes to IN_PROGRESS.
    """

    support_request = models.OneToOneField(
        SupportRequest,
        on_delete=models.CASCADE,
        related_name='case_assignment',
        help_text='The support request being assigned.',
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='assigned_cases',
        help_text='The Advisor this case is assigned to.',
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='case_assignments_made',
        help_text='The Support Officer or Admin who made this assignment.',
    )
    notes = models.TextField(
        blank=True,
        help_text='Optional notes from the officer about this assignment.',
    )
    assigned_at = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    # ----------------------------------------------------------------
    # Validation
    # ----------------------------------------------------------------
    def clean(self):
        errors = {}

        # assigned_to must be an Advisor
        if self.assigned_to_id and hasattr(self.assigned_to, 'role'):
            if self.assigned_to.role != 'ADVISOR':
                errors['assigned_to'] = 'The assigned user must have the Advisor role.'

        # assigned_by must be Support Officer or Admin
        if self.assigned_by_id and hasattr(self.assigned_by, 'role'):
            if self.assigned_by.role not in ('SUPPORT_OFFICER', 'ADMIN'):
                errors['assigned_by'] = (
                    'Only Support Officers or Admins can assign cases.'
                )

        # Cannot assign a CLOSED request
        if self.support_request_id:
            if self.support_request.status == SupportRequest.Status.CLOSED:
                errors['support_request'] = 'Cannot assign a closed support request.'
            # On creation (no pk yet), only PENDING requests can be assigned
            if not self.pk and self.support_request.status != SupportRequest.Status.PENDING:
                errors['support_request'] = (
                    'Only PENDING support requests can be assigned.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f'Case for "{self.support_request.subject}" '
            f'assigned to {self.assigned_to.username}'
        )

    class Meta:
        verbose_name = 'Case Assignment'
        verbose_name_plural = 'Case Assignments'
        ordering = ['-assigned_at']
