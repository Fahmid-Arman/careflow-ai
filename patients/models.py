from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import CheckConstraint, Index, Q


class Patient(models.Model):
    """A synthetic patient identity used for clinic-flow simulation.

    Patients are not Django users and cannot log in; they are created by
    front-desk staff. This model exists only for synthetic/demo OPD and
    diagnostic workflow records. The ``notes`` field is for operational and
    administrative context only, not a clinical or diagnostic record.
    """

    class Sex(models.TextChoices):
        MALE        = 'MALE',        'Male'
        FEMALE      = 'FEMALE',      'Female'
        OTHER       = 'OTHER',       'Other'
        UNSPECIFIED = 'UNSPECIFIED', 'Unspecified'

    patient_code = models.CharField(
        max_length=20,
        unique=True,
        help_text='Unique short patient code, e.g. CFP-000001.',
    )
    full_name = models.CharField(
        max_length=150,
        help_text='Synthetic patient display name.',
    )
    age = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
        help_text='Patient age in years.',
    )
    sex = models.CharField(
        max_length=12,
        choices=Sex.choices,
        default=Sex.UNSPECIFIED,
        help_text='Patient sex.',
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        help_text='Optional contact phone number.',
    )
    risk_flag = models.BooleanField(
        default=False,
        help_text='Operational flag used later for queue prioritisation.',
    )
    notes = models.TextField(
        blank=True,
        help_text='Operational/administrative notes only — not a clinical record.',
    )
    is_synthetic = models.BooleanField(
        default=True,
        help_text='Always true; this system stores synthetic demo data only.',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_patients',
        help_text='Staff user who created this record (null for seed/system data).',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Patient'
        verbose_name_plural = 'Patients'
        ordering = ['-created_at', 'full_name']
        indexes = [
            Index(fields=['full_name'], name='patient_full_name_idx'),
            Index(fields=['risk_flag'], name='patient_risk_flag_idx'),
            Index(fields=['created_at'], name='patient_created_at_idx'),
        ]
        constraints = [
            CheckConstraint(
                condition=Q(age__gt=0),
                name='patient_age_positive',
            ),
            CheckConstraint(
                condition=Q(is_synthetic=True),
                name='patient_is_synthetic_true',
            ),
        ]

    def clean(self):
        errors = {}
        if not self.full_name or not self.full_name.strip():
            errors['full_name'] = 'Full name must not be empty.'
        # This system stores synthetic demo data only.
        if self.is_synthetic is False:
            errors['is_synthetic'] = (
                'CareFlow AI stores synthetic demo data only; '
                'is_synthetic cannot be False.'
            )
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.patient_code} — {self.full_name}'
