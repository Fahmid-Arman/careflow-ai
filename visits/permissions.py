from rest_framework.permissions import BasePermission

from accounts.models import User


class IsClinicStaff(BasePermission):
    """Allow only staff-like roles to act on clinic workflow endpoints.

    Temporary mapping: the final CareFlow staff roles do not exist yet, so the
    existing non-student roles are treated as clinic staff. This will be
    replaced during the role-conversion phase.
    """

    message = 'Only clinic staff roles may perform this action.'

    ALLOWED_ROLES = (
        User.Role.SUPPORT_OFFICER,
        User.Role.ADVISOR,
        User.Role.REVIEWER,
        User.Role.ADMIN,
    )

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and getattr(user, 'role', None) in self.ALLOWED_ROLES
        )
