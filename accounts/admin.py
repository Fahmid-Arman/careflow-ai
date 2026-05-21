from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """
    Custom admin panel configuration for the UniCareFlow User model.
    Extends Django's built-in UserAdmin so we keep all default features
    (password hashing, fieldsets, etc.) and just add the 'role' field.
    """

    # Columns shown in the user list page
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_active', 'is_staff')

    # Sidebar filters
    list_filter = ('role', 'is_active', 'is_staff')

    # Search bar
    search_fields = ('username', 'email', 'first_name', 'last_name')

    # Default ordering in the list
    ordering = ('username',)

    # Add 'role' to the fieldsets shown on the user detail / edit page.
    # We insert it into the first section alongside the standard fields.
    fieldsets = BaseUserAdmin.fieldsets + (
        ('UniCareFlow Role', {'fields': ('role',)}),
    )

    # Also show 'role' when creating a new user via the admin panel
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('UniCareFlow Role', {'fields': ('role',)}),
    )
