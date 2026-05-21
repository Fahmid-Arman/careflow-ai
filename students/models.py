from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class StudentProfile(models.Model):
    """
    Stores extra university-specific information for a Student user.
    One student has exactly one profile (OneToOneField).
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='student_profile',
        help_text='The user account this profile belongs to.',
    )

    student_id = models.CharField(
        max_length=30,
        unique=True,
        help_text='Unique student ID issued by the university (e.g. 22101234).',
    )

    department = models.CharField(
        max_length=100,
        help_text='Department or faculty the student belongs to.',
    )

    year_of_study = models.PositiveSmallIntegerField(
        help_text='Current year of study (1 to 6).',
    )

    phone_number = models.CharField(
        max_length=20,
        blank=True,
        help_text='Student contact phone number.',
    )

    emergency_contact = models.CharField(
        max_length=20,
        blank=True,
        help_text='Emergency contact phone number.',
    )

    address = models.TextField(
        blank=True,
        help_text='Student residential address.',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # ----------------------------------------------------------------
    # Validation
    # ----------------------------------------------------------------
    def clean(self):
        """
        Validate that year_of_study is between 1 and 6.
        Django calls model.clean() during form validation automatically
        when using ModelForm.
        """
        if self.year_of_study is not None:
            if not (1 <= self.year_of_study <= 6):
                raise ValidationError({
                    'year_of_study': 'Year of study must be between 1 and 6.'
                })

    # ----------------------------------------------------------------
    # String representation
    # ----------------------------------------------------------------
    def __str__(self):
        return f'{self.user.username} — {self.student_id}'

    class Meta:
        verbose_name = 'Student Profile'
        verbose_name_plural = 'Student Profiles'
        ordering = ['student_id']
