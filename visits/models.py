from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import CheckConstraint, F, Index, Q, UniqueConstraint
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


class ClassificationResult(models.Model):
    """A service-lane classification result for a patient visit.

    Stores which operational lane the system suggested for a visit, together
    with a confidence score and a structured explanation of the rule and terms
    that produced the suggestion. This is an operational routing suggestion
    only — it is not a diagnosis — and staff can override it later.
    """

    class Method(models.TextChoices):
        RULE_BASED = 'RULE_BASED', 'Rule-based'
        ML_MODEL   = 'ML_MODEL',   'ML Model'

    visit = models.ForeignKey(
        PatientVisit,
        on_delete=models.CASCADE,
        related_name='classification_results',
        help_text='The visit this classification belongs to.',
    )
    predicted_lane = models.ForeignKey(
        'catalog.ServiceLane',
        on_delete=models.PROTECT,
        related_name='classification_results',
        help_text='The operational service lane suggested for the visit.',
    )
    predicted_urgency = models.CharField(
        max_length=12,
        choices=PatientVisit.UrgencyHint.choices,
        default=PatientVisit.UrgencyHint.UNKNOWN,
        help_text='Operational urgency suggested for the visit.',
    )
    confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        help_text='Confidence score between 0 and 1.',
    )
    method = models.CharField(
        max_length=12,
        choices=Method.choices,
        default=Method.RULE_BASED,
        help_text='How this classification was produced.',
    )
    explanation = models.JSONField(
        help_text='Fired rule, matched terms, and signals behind the suggestion.',
    )
    model_version = models.CharField(
        max_length=32,
        default='rules-v1',
        help_text='Version identifier of the rule set or model used.',
    )
    is_current = models.BooleanField(
        default=True,
        help_text='Whether this is the current classification for the visit.',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='classification_results',
        help_text='Staff user who triggered this classification (null for system runs).',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Classification Result'
        verbose_name_plural = 'Classification Results'
        ordering = ['-created_at']
        indexes = [
            Index(fields=['visit', 'is_current'], name='clsres_visit_current_idx'),
            Index(fields=['method'], name='clsres_method_idx'),
            Index(fields=['created_at'], name='clsres_created_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(confidence__gte=0) & Q(confidence__lte=1),
                name='clsres_confidence_0_to_1',
            ),
            UniqueConstraint(
                fields=['visit'],
                condition=Q(is_current=True),
                name='clsres_current_per_visit_uniq',
            ),
        ]

    def clean(self):
        errors = {}

        if self.confidence is not None and not (0 <= self.confidence <= 1):
            errors['confidence'] = 'Confidence must be between 0 and 1 inclusive.'

        if not self.explanation:
            errors['explanation'] = 'Explanation must not be empty.'

        # Only one current classification per visit.
        if self.is_current and self.visit_id:
            conflict = ClassificationResult.objects.filter(
                visit_id=self.visit_id,
                is_current=True,
            ).exclude(pk=self.pk)
            if conflict.exists():
                errors['is_current'] = (
                    'This visit already has a current classification result.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f'{self.visit.visit_code} → {self.predicted_lane.code} '
            f'({self.confidence})'
        )


class WaitTimeEstimate(models.Model):
    """A snapshot of queue waiting-time estimation for a patient visit.

    Each estimate records how long a visit is expected to wait in a department
    queue plus its expected service time, together with the calculation inputs
    that produced the numbers. Estimates are operational planning aids only.
    """

    class Method(models.TextChoices):
        DETERMINISTIC_V1 = 'DETERMINISTIC_V1', 'Deterministic v1'
        MANUAL_OVERRIDE  = 'MANUAL_OVERRIDE',  'Manual Override'

    visit = models.ForeignKey(
        PatientVisit,
        on_delete=models.CASCADE,
        related_name='wait_time_estimates',
        help_text='The visit this estimate belongs to.',
    )
    department = models.ForeignKey(
        'catalog.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='wait_time_estimates',
        help_text='The department queue this estimate was calculated for.',
    )
    queue_entry = models.ForeignKey(
        QueueEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='wait_time_estimates',
        help_text='The queue entry this estimate was calculated from, if any.',
    )
    queue_wait_minutes = models.PositiveIntegerField(
        help_text='Estimated minutes the visit will wait in the queue.',
    )
    service_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text='Estimated minutes needed to serve the visit.',
    )
    total_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text='Estimated total minutes: queue wait plus service time.',
    )
    method = models.CharField(
        max_length=20,
        choices=Method.choices,
        default=Method.DETERMINISTIC_V1,
        help_text='How this estimate was produced.',
    )
    inputs = models.JSONField(
        help_text='Calculation inputs: patients ahead, capacity, and assumptions.',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='wait_time_estimates',
        help_text='Staff user who requested this estimate (null for system runs).',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Wait Time Estimate'
        verbose_name_plural = 'Wait Time Estimates'
        ordering = ['-created_at']
        indexes = [
            Index(fields=['visit', 'created_at'], name='wte_visit_created_idx'),
            Index(fields=['department', 'created_at'], name='wte_dept_created_idx'),
            Index(fields=['method'], name='wte_method_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(queue_wait_minutes__gte=0),
                name='wte_queue_wait_non_negative',
            ),
            CheckConstraint(
                condition=Q(service_minutes__gt=0),
                name='wte_service_minutes_positive',
            ),
            CheckConstraint(
                condition=Q(total_minutes__gt=0),
                name='wte_total_minutes_positive',
            ),
            CheckConstraint(
                condition=Q(total_minutes__gte=F('service_minutes')),
                name='wte_total_gte_service',
            ),
        ]

    def clean(self):
        errors = {}

        if not self.inputs:
            errors['inputs'] = 'Calculation inputs must not be empty.'

        if (self.total_minutes is not None and self.service_minutes is not None
                and self.total_minutes < self.service_minutes):
            errors['total_minutes'] = (
                'Total minutes cannot be less than service minutes.'
            )

        if self.queue_entry_id:
            if self.visit_id and self.queue_entry.visit_id != self.visit_id:
                errors['queue_entry'] = (
                    'Queue entry must belong to the same visit as this estimate.'
                )
            if (self.department_id
                    and self.queue_entry.department_id != self.department_id):
                errors['department'] = (
                    'Department must match the queue entry department.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.visit.visit_code} — {self.total_minutes} min'


class VisitFlowPlan(models.Model):
    """A generated operational flow plan for a patient visit.

    The plan is an ordered set of clinic service steps (registration, payment,
    sample collection, and so on) describing the operational route a visit
    follows. It is a clinic workflow aid only — not diagnosis, treatment, or
    medical advice.
    """

    class Method(models.TextChoices):
        RULE_BASED_V1 = 'RULE_BASED_V1', 'Rule-based v1'

    visit = models.OneToOneField(
        PatientVisit,
        on_delete=models.CASCADE,
        related_name='flow_plan',
        help_text='The visit this flow plan belongs to.',
    )
    method = models.CharField(
        max_length=16,
        choices=Method.choices,
        default=Method.RULE_BASED_V1,
        help_text='How this flow plan was produced.',
    )
    total_expected_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text='Sum of the expected minutes of all steps.',
    )
    is_current = models.BooleanField(
        default=True,
        help_text='Whether this is the current flow plan for the visit.',
    )
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generated_flow_plans',
        help_text='Staff user who generated this plan (null for system runs).',
    )
    generated_at = models.DateTimeField(
        default=timezone.now,
        help_text='When this plan was generated.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Visit Flow Plan'
        verbose_name_plural = 'Visit Flow Plans'
        ordering = ['-generated_at']
        indexes = [
            Index(fields=['method'], name='vfp_method_idx'),
            Index(fields=['generated_at'], name='vfp_generated_idx'),
            Index(fields=['is_current'], name='vfp_current_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(total_expected_minutes__gt=0),
                name='vfp_total_minutes_positive',
            ),
        ]

    def __str__(self):
        return f'{self.visit.visit_code} — {self.total_expected_minutes} min plan'


class DiagnosticStep(models.Model):
    """One ordered service step in a visit flow plan.

    Steps are operational clinic stations (payment counter, sample collection,
    doctor review desk), each with an expected duration and a simple status
    lifecycle managed by staff.
    """

    class StepType(models.TextChoices):
        REGISTRATION        = 'REGISTRATION',        'Registration'
        PAYMENT             = 'PAYMENT',             'Payment'
        SAMPLE_COLLECTION   = 'SAMPLE_COLLECTION',   'Sample Collection'
        IMAGING             = 'IMAGING',             'Imaging'
        REPORT_COLLECTION   = 'REPORT_COLLECTION',   'Report Collection'
        DOCTOR_REVIEW       = 'DOCTOR_REVIEW',       'Doctor Review'
        DOCTOR_CONSULTATION = 'DOCTOR_CONSULTATION', 'Doctor Consultation'
        PHARMACY            = 'PHARMACY',            'Pharmacy'
        ADMIN_BILLING       = 'ADMIN_BILLING',       'Admin/Billing'
        URGENT_REVIEW       = 'URGENT_REVIEW',       'Urgent Review'
        EMERGENCY_DESK      = 'EMERGENCY_DESK',      'Emergency Desk'

    class Status(models.TextChoices):
        PENDING     = 'PENDING',     'Pending'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        DONE        = 'DONE',        'Done'
        SKIPPED     = 'SKIPPED',     'Skipped'
        CANCELLED   = 'CANCELLED',   'Cancelled'

    # Statuses in which the respective timestamps are meaningful.
    STARTED_STATUSES = (Status.IN_PROGRESS, Status.DONE, Status.SKIPPED,
                        Status.CANCELLED)
    COMPLETED_STATUSES = (Status.DONE, Status.SKIPPED, Status.CANCELLED)

    flow_plan = models.ForeignKey(
        VisitFlowPlan,
        on_delete=models.CASCADE,
        related_name='steps',
        help_text='The flow plan this step belongs to.',
    )
    sequence = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text='Position of this step within the plan, starting at 1.',
    )
    step_type = models.CharField(
        max_length=20,
        choices=StepType.choices,
        help_text='Operational type of this step.',
    )
    label = models.CharField(
        max_length=100,
        help_text='Human-readable label, e.g. Payment Counter.',
    )
    department = models.ForeignKey(
        'catalog.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='diagnostic_steps',
        help_text='Department serving this step, if known.',
    )
    queue_entry = models.ForeignKey(
        QueueEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='diagnostic_steps',
        help_text='Queue entry linked to this step, if any.',
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
        help_text='Current status of this step.',
    )
    expected_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text='Expected minutes to complete this step.',
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Diagnostic Step'
        verbose_name_plural = 'Diagnostic Steps'
        ordering = ['sequence']
        indexes = [
            Index(fields=['flow_plan', 'sequence'], name='dstep_plan_seq_idx'),
            Index(fields=['status'], name='dstep_status_idx'),
            Index(fields=['department', 'status'], name='dstep_dept_status_idx'),
            Index(fields=['step_type'], name='dstep_type_idx'),
        ]
        constraints = [
            UniqueConstraint(
                fields=['flow_plan', 'sequence'],
                name='dstep_plan_seq_uniq',
            ),
            CheckConstraint(
                condition=Q(sequence__gt=0),
                name='dstep_sequence_positive',
            ),
            CheckConstraint(
                condition=Q(expected_minutes__gt=0),
                name='dstep_minutes_positive',
            ),
        ]

    def clean(self):
        errors = {}

        if not self.label or not self.label.strip():
            errors['label'] = 'Label must not be empty.'

        # Linked queue entry must belong to the same visit as the plan.
        if self.queue_entry_id and self.flow_plan_id:
            if self.queue_entry.visit_id != self.flow_plan.visit_id:
                errors['queue_entry'] = (
                    'Queue entry must belong to the same visit as the flow plan.'
                )
        if (self.queue_entry_id and self.department_id
                and self.queue_entry.department_id != self.department_id):
            errors['department'] = (
                'Department must match the queue entry department.'
            )

        # Timestamp/status consistency.
        if self.started_at is not None and self.status not in self.STARTED_STATUSES:
            errors['started_at'] = (
                'started_at can only be set when status is IN_PROGRESS, DONE, '
                'SKIPPED, or CANCELLED.'
            )
        if self.completed_at is not None and self.status not in self.COMPLETED_STATUSES:
            errors['completed_at'] = (
                'completed_at can only be set when status is DONE, SKIPPED, '
                'or CANCELLED.'
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.flow_plan.visit.visit_code} — {self.sequence}. {self.label}'


class StaffOverride(models.Model):
    """A staff accept/override decision for a system recommendation.

    Every decision stores the system recommendation snapshot, the staff
    decision snapshot, a mandatory human reason, who decided, and whether the
    decision was applied. This is the accountability record for all
    operational recommendations (service lane, priority, wait time, flow plan,
    step status, routing).
    """

    class OverrideType(models.TextChoices):
        LANE_CLASSIFICATION = 'LANE_CLASSIFICATION', 'Lane Classification'
        PRIORITY_SCORE      = 'PRIORITY_SCORE',      'Priority Score'
        WAIT_TIME_ESTIMATE  = 'WAIT_TIME_ESTIMATE',  'Wait Time Estimate'
        FLOW_PLAN           = 'FLOW_PLAN',           'Flow Plan'
        STEP_STATUS         = 'STEP_STATUS',         'Step Status'
        ROUTING             = 'ROUTING',             'Routing'

    class DecisionType(models.TextChoices):
        ACCEPT_RECOMMENDATION   = 'ACCEPT_RECOMMENDATION',   'Accept Recommendation'
        OVERRIDE_RECOMMENDATION = 'OVERRIDE_RECOMMENDATION', 'Override Recommendation'

    visit = models.ForeignKey(
        PatientVisit,
        on_delete=models.CASCADE,
        related_name='staff_overrides',
        help_text='The visit this decision belongs to.',
    )
    staff = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='staff_overrides',
        help_text='The staff user who made this decision.',
    )
    override_type = models.CharField(
        max_length=20,
        choices=OverrideType.choices,
        help_text='Which kind of recommendation this decision is about.',
    )
    decision_type = models.CharField(
        max_length=24,
        choices=DecisionType.choices,
        help_text='Whether staff accepted or overrode the recommendation.',
    )
    system_recommendation = models.JSONField(
        help_text='Snapshot of what the system recommended.',
    )
    staff_decision = models.JSONField(
        help_text='Snapshot of what the staff decided.',
    )
    reason = models.TextField(
        help_text='Mandatory human explanation for this decision.',
    )
    applied = models.BooleanField(
        default=False,
        help_text='Whether the staff decision has been applied to the visit.',
    )
    applied_at = models.DateTimeField(null=True, blank=True)
    related_classification = models.ForeignKey(
        ClassificationResult,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='staff_overrides',
        help_text='Classification result this decision reviews, if any.',
    )
    related_wait_estimate = models.ForeignKey(
        WaitTimeEstimate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='staff_overrides',
        help_text='Wait-time estimate this decision reviews, if any.',
    )
    related_flow_plan = models.ForeignKey(
        VisitFlowPlan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='staff_overrides',
        help_text='Flow plan this decision reviews, if any.',
    )
    related_step = models.ForeignKey(
        DiagnosticStep,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='staff_overrides',
        help_text='Flow-plan step this decision reviews, if any.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Staff Override'
        verbose_name_plural = 'Staff Overrides'
        ordering = ['-created_at']
        indexes = [
            Index(fields=['visit', 'created_at'], name='sovr_visit_created_idx'),
            Index(fields=['staff', 'created_at'], name='sovr_staff_created_idx'),
            Index(fields=['override_type'], name='sovr_type_idx'),
            Index(fields=['decision_type'], name='sovr_decision_idx'),
            Index(fields=['applied'], name='sovr_applied_idx'),
            Index(fields=['created_at'], name='sovr_created_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=~Q(reason=''),
                name='sovr_reason_not_empty',
            ),
            CheckConstraint(
                condition=(
                    Q(applied=True, applied_at__isnull=False)
                    | Q(applied=False, applied_at__isnull=True)
                ),
                name='sovr_applied_at_consistent',
            ),
        ]

    def clean(self):
        errors = {}

        if not self.system_recommendation:
            errors['system_recommendation'] = (
                'System recommendation snapshot must not be empty.'
            )
        if not self.staff_decision:
            errors['staff_decision'] = (
                'Staff decision snapshot must not be empty.'
            )
        if not self.reason or not self.reason.strip():
            errors['reason'] = 'A reason is required for every decision.'

        if self.applied and self.applied_at is None:
            errors['applied_at'] = 'applied_at must be set when applied is true.'
        if not self.applied and self.applied_at is not None:
            errors['applied_at'] = 'applied_at must be empty until the decision is applied.'

        # An override must differ from the recommendation; identical snapshots
        # should be recorded as an accept decision instead.
        if (self.decision_type == self.DecisionType.OVERRIDE_RECOMMENDATION
                and self.system_recommendation
                and self.staff_decision == self.system_recommendation):
            errors['staff_decision'] = (
                'An override decision must differ from the system '
                'recommendation; use an accept decision instead.'
            )

        # Related objects must belong to the same visit.
        if self.visit_id:
            if (self.related_classification_id
                    and self.related_classification.visit_id != self.visit_id):
                errors['related_classification'] = (
                    'Related classification must belong to the same visit.'
                )
            if (self.related_wait_estimate_id
                    and self.related_wait_estimate.visit_id != self.visit_id):
                errors['related_wait_estimate'] = (
                    'Related wait-time estimate must belong to the same visit.'
                )
            if (self.related_flow_plan_id
                    and self.related_flow_plan.visit_id != self.visit_id):
                errors['related_flow_plan'] = (
                    'Related flow plan must belong to the same visit.'
                )
            if (self.related_step_id
                    and self.related_step.flow_plan.visit_id != self.visit_id):
                errors['related_step'] = (
                    'Related step must belong to the same visit.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f'{self.visit.visit_code} — {self.override_type} — '
            f'{self.decision_type} by {self.staff.username}'
        )
