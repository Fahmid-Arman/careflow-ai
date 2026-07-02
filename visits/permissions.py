from rest_framework.permissions import BasePermission

from accounts.models import User


class IsClinicStaff(BasePermission):
    """Allow only clinic staff roles to act on clinic workflow endpoints.

    Coarse clinic-staff gate: any clinic staff role may call any clinic
    endpoint. Granular per-endpoint permissions arrive in a later phase.
    Legacy roles (student, support officer, advisor, reviewer) are denied
    from the new API endpoints.
    """

    message = 'Only clinic staff roles may perform this action.'

    ALLOWED_ROLES = (
        User.Role.ADMIN,
        User.Role.FRONT_DESK,
        User.Role.TRIAGE_NURSE,
        User.Role.PROVIDER,
        User.Role.DIAGNOSTIC_STAFF,
    )

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and getattr(user, 'role', None) in self.ALLOWED_ROLES
        )
