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
    # Role choices
    # ----------------------------------------------------------------
    class Role(models.TextChoices):
        STUDENT         = 'STUDENT',         'Student'
        SUPPORT_OFFICER = 'SUPPORT_OFFICER',  'Support Officer'
        ADVISOR         = 'ADVISOR',          'Advisor / Counselor'
        REVIEWER        = 'REVIEWER',         'Reviewer'
        ADMIN           = 'ADMIN',            'Admin'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
        help_text='The role determines what this user can do in the system.',
    )

    # ----------------------------------------------------------------
    # Role helper properties
    # Each returns True if the user has that specific role.
    # Use these in views and templates instead of comparing strings directly.
    # ----------------------------------------------------------------

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_support_officer(self):
        return self.role == self.Role.SUPPORT_OFFICER

    @property
    def is_advisor(self):
        return self.role == self.Role.ADVISOR

    @property
    def is_reviewer(self):
        return self.role == self.Role.REVIEWER

    @property
    def is_admin_role(self):
        """
        Returns True if the user's role is ADMIN.
        Note: named 'is_admin_role' to avoid conflict with Django's
        built-in 'is_superuser' / 'is_staff' attributes.
        """
        return self.role == self.Role.ADMIN

    # ----------------------------------------------------------------
    # String representation
    # ----------------------------------------------------------------
    def __str__(self):
        return f'{self.username} ({self.get_role_display()})'

    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['username']
