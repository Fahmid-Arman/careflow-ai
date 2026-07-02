from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import CheckConstraint, Index, Q, UniqueConstraint
from django.utils import timezone


class PatientVisit(models.Model):
    """One OPD/clinic/diagnostic visit by a synthetic patient.

    This is an operational workflow record: it tracks how a visit moves
    through the clinic (registration, waiting, service, completion). It holds
    operational intake text only and is not a diagnostic or clinical record.
    """

    class VisitType(models.TextChoices):
        WALK_IN     = 'WALK_IN',     'Walk-in'
        APPOINTMENT = 'APPOINTMENT', 'Appointment'

    class UrgencyHint(models.TextChoices):
        LOW      = 'LOW',      'Low'
        MEDIUM   = 'MEDIUM',   'Medium'
        HIGH     = 'HIGH',     'High'
        CRITICAL = 'CRITICAL', 'Critical'
        UNKNOWN  = 'UNKNOWN',  'Unknown'

    class Status(models.TextChoices):
        REGISTERED    = 'REGISTERED',    'Registered'
        WAITING       = 'WAITING',       'Waiting'
        CALLED        = 'CALLED',        'Called'
        IN_SERVICE    = 'IN_SERVICE',    'In Service'
        IN_DIAGNOSTIC = 'IN_DIAGNOSTIC', 'In Diagnostic'
        COMPLETED     = 'COMPLETED',     'Completed'
        CANCELLED     = 'CANCELLED',     'Cancelled'

    # Statuses in which a started_at timestamp is meaningful.
    STARTED_STATUSES = (
        Status.CALLED, Status.IN_SERVICE, Status.IN_DIAGNOSTIC,
        Status.COMPLETED, Status.CANCELLED,
    )

    visit_code = models.CharField(
        max_length=20,
        unique=True,
        help_text='Unique short visit code, e.g. CFV-000001.',
    )
    patient = models.ForeignKey(
        'patients.Patient',
        on_delete=models.PROTECT,
        related_name='visits',
        help_text='The synthetic patient this visit belongs to.',
    )
    visit_type = models.CharField(
        max_length=12,
        choices=VisitType.choices,
        help_text='Whether the patient walked in or had an appointment.',
    )
    chief_complaint_text = models.TextField(
        help_text='Operational intake text only — not a diagnosis.',
    )
    urgency_hint = models.CharField(
        max_length=12,
        choices=UrgencyHint.choices,
        default=UrgencyHint.UNKNOWN,
        help_text='Optional operational urgency hint provided at intake.',
    )
    risk_flag = models.BooleanField(
        default=False,
        help_text='Operational flag used later for queue prioritisation.',
    )
    service_lane = models.ForeignKey(
        'catalog.ServiceLane',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='visits',
        help_text='Assigned operational lane (may be set later by classification).',
    )
    department = models.ForeignKey(
        'catalog.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='visits',
        help_text='Routed department (may be set later by routing).',
    )
    assigned_provider = models.ForeignKey(
        'catalog.Provider',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_visits',
        help_text='Provider assigned to serve this visit, if any.',
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.REGISTERED,
        help_text='Current operational status of the visit.',
    )
    priority_score = models.PositiveIntegerField(
        default=0,
        help_text='Queue priority score; set by the scoring service later.',
    )
    arrival_time = models.DateTimeField(
        default=timezone.now,
        help_text='When the patient arrived for this visit.',
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_visits',
        help_text='Staff user who created this visit (null for seed/system data).',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Patient Visit'
        verbose_name_plural = 'Patient Visits'
        ordering = ['-arrival_time']
        indexes = [
            Index(fields=['status'], name='visit_status_idx'),
            Index(fields=['arrival_time'], name='visit_arrival_idx'),
            Index(fields=['priority_score'], name='visit_priority_idx'),
            Index(fields=['status', 'department', 'priority_score'],
                  name='visit_status_dept_prio_idx'),
            Index(fields=['status', 'service_lane', 'priority_score'],
                  name='visit_status_lane_prio_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(priority_score__gte=0),
                name='visit_priority_non_negative',
            ),
        ]

    def clean(self):
        errors = {}

        if not self.chief_complaint_text or not self.chief_complaint_text.strip():
            errors['chief_complaint_text'] = 'Chief complaint text must not be empty.'

        # Timestamp/status consistency.
        if self.completed_at is not None and self.status != self.Status.COMPLETED:
            errors['completed_at'] = 'completed_at can only be set when status is COMPLETED.'
        if self.cancelled_at is not None and self.status != self.Status.CANCELLED:
            errors['cancelled_at'] = 'cancelled_at can only be set when status is CANCELLED.'
        if self.started_at is not None and self.status not in self.STARTED_STATUSES:
            errors['started_at'] = (
                'started_at can only be set when status is CALLED, IN_SERVICE, '
                'IN_DIAGNOSTIC, COMPLETED, or CANCELLED.'
            )

        # Assigned provider must belong to the visit's department.
        if (self.assigned_provider_id and self.department_id
                and self.assigned_provider.department_id != self.department_id):
            errors['assigned_provider'] = (
                'Assigned provider must belong to the same department as the visit.'
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.visit_code} — {self.patient.patient_code}'


class QueueEntry(models.Model):
    """A patient visit's presence in a department/service queue.

    A visit may pass through more than one department queue over its lifetime
    (for example, a consultation queue and then a diagnostic queue).
    """

    class State(models.TextChoices):
        QUEUED     = 'QUEUED',     'Queued'
        CALLED     = 'CALLED',     'Called'
        IN_SERVICE = 'IN_SERVICE', 'In Service'
        DONE       = 'DONE',       'Done'
        SKIPPED    = 'SKIPPED',    'Skipped'
        CANCELLED  = 'CANCELLED',  'Cancelled'

    # States in which a queue entry is still occupying the queue.
    ACTIVE_STATES = (State.QUEUED, State.CALLED, State.IN_SERVICE)
    CALLED_STATES = (State.CALLED, State.IN_SERVICE, State.DONE,
                     State.SKIPPED, State.CANCELLED)
    STARTED_STATES = (State.IN_SERVICE, State.DONE)
    COMPLETED_STATES = (State.DONE, State.SKIPPED, State.CANCELLED)

    visit = models.ForeignKey(
        PatientVisit,
        on_delete=models.CASCADE,
        related_name='queue_entries',
        help_text='The visit this queue entry represents.',
    )
    department = models.ForeignKey(
        'catalog.Department',
        on_delete=models.PROTECT,
        related_name='queue_entries',
        help_text='The department queue this entry belongs to.',
    )
    service_lane = models.ForeignKey(
        'catalog.ServiceLane',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='queue_entries',
        help_text='Operational lane for this queue entry, if known.',
    )
    assigned_provider = models.ForeignKey(
        'catalog.Provider',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='queue_entries',
        help_text='Provider assigned to serve this queue entry, if any.',
    )
    priority_score = models.PositiveIntegerField(
        default=0,
        help_text='Queue priority score; set by the scoring service later.',
    )
    state = models.CharField(
        max_length=12,
        choices=State.choices,
        default=State.QUEUED,
        help_text='Current state of this queue entry.',
    )
    enqueued_at = models.DateTimeField(
        default=timezone.now,
        help_text='When this entry joined the queue.',
    )
    called_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Queue Entry'
        verbose_name_plural = 'Queue Entries'
        # Simple, safe default; priority-based queue ordering is computed by the
        # scoring service in a later phase, not by the model default.
        ordering = ['-enqueued_at']
        indexes = [
            Index(fields=['state'], name='qentry_state_idx'),
            Index(fields=['priority_score'], name='qentry_priority_idx'),
            Index(fields=['enqueued_at'], name='qentry_enqueued_idx'),
            Index(fields=['department', 'state', 'priority_score'],
                  name='qentry_dept_state_prio_idx'),
            Index(fields=['department', 'state', 'enqueued_at'],
                  name='qentry_dept_state_enq_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(priority_score__gte=0),
                name='qentry_priority_non_negative',
            ),
            # Values mirror ACTIVE_STATES; literals are required here because a
            # nested Meta cannot reference the outer class attribute.
            UniqueConstraint(
                fields=['visit', 'department'],
                condition=Q(state__in=['QUEUED', 'CALLED', 'IN_SERVICE']),
                name='qentry_active_visit_dept_uniq',
            ),
        ]

    def clean(self):
        errors = {}

        # Assigned provider must belong to this queue entry's department.
        if (self.assigned_provider_id and self.department_id
                and self.assigned_provider.department_id != self.department_id):
            errors['assigned_provider'] = (
                'Assigned provider must belong to the same department as the queue entry.'
            )

        # Timestamp/state consistency.
        if self.called_at is not None and self.state not in self.CALLED_STATES:
            errors['called_at'] = (
                'called_at can only be set when state is CALLED, IN_SERVICE, '
                'DONE, SKIPPED, or CANCELLED.'
            )
        if self.started_at is not None and self.state not in self.STARTED_STATES:
            errors['started_at'] = (
                'started_at can only be set when state is IN_SERVICE or DONE.'
            )
        if self.completed_at is not None and self.state not in self.COMPLETED_STATES:
            errors['completed_at'] = (
                'completed_at can only be set when state is DONE, SKIPPED, or CANCELLED.'
            )

        # Prevent duplicate active queue entries for the same visit + department.
        if self.visit_id and self.department_id and self.state in self.ACTIVE_STATES:
            conflict = QueueEntry.objects.filter(
                visit_id=self.visit_id,
                department_id=self.department_id,
                state__in=self.ACTIVE_STATES,
            ).exclude(pk=self.pk)
            if conflict.exists():
                errors['visit'] = (
                    'This visit already has an active queue entry in this department.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.visit.visit_code} — {self.department.code} — {self.state}'
