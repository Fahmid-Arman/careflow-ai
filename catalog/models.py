from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import CheckConstraint, Index, Q


class Department(models.Model):
    """A clinic department, counter, or operational service unit.

    Departments are stable reference data. Active departments are later used
    for routing patient visits and estimating waiting time.
    """

    code = models.CharField(
        max_length=32,
        unique=True,
        help_text='Short unique code, e.g. GENERAL_MED, EMERGENCY, DIAGNOSTICS.',
    )
    name = models.CharField(
        max_length=100,
        help_text='Human-readable department name.',
    )
    description = models.TextField(
        blank=True,
        help_text='Optional description of the department.',
    )
    floor = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text='Optional floor number.',
    )
    room_prefix = models.CharField(
        max_length=8,
        blank=True,
        help_text='Optional room prefix, e.g. G, E, D.',
    )
    base_service_minutes = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
        help_text='Baseline minutes to serve one patient in this department.',
    )
    parallel_capacity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text='Number of patients that can be served in parallel.',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Only active departments are used for routing.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Department'
        verbose_name_plural = 'Departments'
        ordering = ['-is_active', 'name']
        indexes = [
            Index(fields=['is_active'], name='cat_dept_active_idx'),
            Index(fields=['name'], name='cat_dept_name_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(base_service_minutes__gt=0),
                name='dept_service_minutes_positive',
            ),
            CheckConstraint(
                condition=Q(parallel_capacity__gt=0),
                name='dept_parallel_cap_positive',
            ),
        ]

    def __str__(self):
        return f'{self.code} — {self.name}'


class ServiceLane(models.Model):
    """An operational lane assigned to a patient visit.

    A service lane is the clinic route a visit follows (for example, emergency
    attention or a diagnostic test). This is operational routing only, not a
    medical classification.
    """

    class Code(models.TextChoices):
        EMERGENCY_ATTENTION  = 'EMERGENCY_ATTENTION',  'Emergency Attention'
        GENERAL_CONSULTATION = 'GENERAL_CONSULTATION', 'General Consultation'
        FOLLOW_UP_VISIT      = 'FOLLOW_UP_VISIT',      'Follow-up Visit'
        DIAGNOSTIC_TEST      = 'DIAGNOSTIC_TEST',      'Diagnostic Test'
        REPORT_REVIEW        = 'REPORT_REVIEW',        'Report Review'
        MEDICATION_REFILL    = 'MEDICATION_REFILL',    'Medication Refill'
        ADMIN_BILLING_HELP   = 'ADMIN_BILLING_HELP',   'Admin/Billing Help'

    code = models.CharField(
        max_length=32,
        choices=Code.choices,
        unique=True,
        help_text='Unique operational lane code.',
    )
    name = models.CharField(
        max_length=100,
        help_text='Human-readable lane name.',
    )
    description = models.TextField(
        blank=True,
        help_text='Optional description of the lane.',
    )
    default_department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='default_for_lanes',
        help_text='Department a visit in this lane is routed to by default.',
    )
    base_priority = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text='Baseline priority weight; higher is served sooner.',
    )
    base_service_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text='Baseline minutes to serve a visit in this lane.',
    )
    requires_diagnostic_flow = models.BooleanField(
        default=False,
        help_text='Whether visits in this lane follow a diagnostic step flow.',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Only active lanes are used for classification and routing.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Service Lane'
        verbose_name_plural = 'Service Lanes'
        ordering = ['-base_priority', 'name']
        indexes = [
            Index(fields=['is_active'], name='cat_lane_active_idx'),
            Index(fields=['requires_diagnostic_flow'], name='cat_lane_diagflow_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(base_priority__gt=0),
                name='lane_base_priority_positive',
            ),
            CheckConstraint(
                condition=Q(base_service_minutes__gt=0),
                name='lane_service_minutes_positive',
            ),
        ]

    def __str__(self):
        return f'{self.code} — {self.name}'


class Provider(models.Model):
    """A doctor/provider profile linked to a staff user account.

    Providers serve patients within a department.
    """

    # Temporary mapping until the role-conversion phase introduces a dedicated
    # provider/doctor role. For now, a Provider must be backed by a user with
    # the current ADVISOR role; this check is revisited in that later phase.
    PROVIDER_ROLE = 'ADVISOR'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='provider_profile',
        help_text='The staff user account this provider profile belongs to.',
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='providers',
        help_text='The department this provider works in.',
    )
    display_name = models.CharField(
        max_length=150,
        blank=True,
        help_text='Optional display name, e.g. Dr. Rahman.',
    )
    specialization_label = models.CharField(
        max_length=100,
        blank=True,
        help_text='Optional specialization label, e.g. General Medicine.',
    )
    average_consultation_minutes = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
        help_text='Average minutes this provider spends per patient.',
    )
    max_daily_visits = models.PositiveIntegerField(
        default=30,
        validators=[MinValueValidator(1)],
        help_text='Maximum number of visits this provider handles per day.',
    )
    room_number = models.CharField(
        max_length=16,
        blank=True,
        help_text='Optional room number.',
    )
    floor = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text='Optional floor number.',
    )
    is_available = models.BooleanField(
        default=True,
        help_text='Whether this provider is currently available to serve.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Provider'
        verbose_name_plural = 'Providers'
        ordering = ['department__name', 'display_name']
        indexes = [
            Index(fields=['is_available'], name='cat_prov_available_idx'),
            Index(fields=['department', 'is_available'], name='cat_prov_dept_avail_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(average_consultation_minutes__gt=0),
                name='provider_consult_min_positive',
            ),
            CheckConstraint(
                condition=Q(max_daily_visits__gt=0),
                name='provider_max_daily_positive',
            ),
        ]

    def clean(self):
        errors = {}
        # Temporary role mapping: the dedicated provider role does not exist
        # yet, so providers are backed by ADVISOR users during this phase.
        if self.user_id and hasattr(self.user, 'role'):
            if self.user.role != self.PROVIDER_ROLE:
                errors['user'] = (
                    'Provider.user must be a user with the ADVISOR role '
                    '(temporary mapping until the provider role is introduced).'
                )
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        name = self.display_name or self.user.get_full_name() or self.user.username
        return f'{name} ({self.department.code})'
