from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom User model for UniCareFlow.

    Extends Django's built-in AbstractUser so we keep all the standard
    fields (username, email, password, first_name, last_name, is_active,
    is_staff, is_superuser, date_joined, last_login) and just add our
    own 'role' field to support role-based access control.
    """

    # ----------------------------------------------------------------
    # Role choices — CareFlow AI clinic staff roles
    # ----------------------------------------------------------------
    class Role(models.TextChoices):
        ADMIN            = 'ADMIN',            'Admin'
        FRONT_DESK       = 'FRONT_DESK',       'Front Desk Officer'
        TRIAGE_NURSE     = 'TRIAGE_NURSE',     'Triage Nurse'
        PROVIDER         = 'PROVIDER',         'Doctor / Provider'
        DIAGNOSTIC_STAFF = 'DIAGNOSTIC_STAFF', 'Diagnostic Staff'

    # FRONT_DESK is the least-privileged operational default for staff
    # accounts created without an explicit role. Patients are never users.
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.FRONT_DESK,
        help_text='The role determines what this user can do in the system.',
    )

    # ----------------------------------------------------------------
    # Role helper properties
    # Each returns True if the user has that specific role.
    # Use these in views and templates instead of comparing strings directly.
    # ----------------------------------------------------------------

    @property
    def is_admin_role(self):
        """
        Returns True if the user's role is ADMIN.
        Note: named 'is_admin_role' to avoid conflict with Django's
        built-in 'is_superuser' / 'is_staff' attributes.
        """
        return self.role == self.Role.ADMIN

    @property
    def is_front_desk(self):
        return self.role == self.Role.FRONT_DESK

    @property
    def is_triage_nurse(self):
        return self.role == self.Role.TRIAGE_NURSE

    @property
    def is_provider(self):
        return self.role == self.Role.PROVIDER

    @property
    def is_diagnostic_staff(self):
        return self.role == self.Role.DIAGNOSTIC_STAFF

    # ----------------------------------------------------------------
    # String representation
    # ----------------------------------------------------------------
    def __str__(self):
        return f'{self.username} ({self.get_role_display()})'

    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['username']
