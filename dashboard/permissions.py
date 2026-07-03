from accounts.models import User

from visits.permissions import ClinicRolePermission


class CanViewDashboardStats(ClinicRolePermission):
    """Allow management/operations roles to read the clinic dashboard.

    Providers and diagnostic staff use the queue and step endpoints but do not
    see the global operations dashboard in this phase. Anonymous users and
    non-management roles are denied.
    """

    message = 'Your role may not view dashboard statistics.'
    allowed_roles = frozenset({
        User.Role.ADMIN,
        User.Role.FRONT_DESK,
        User.Role.TRIAGE_NURSE,
    })
