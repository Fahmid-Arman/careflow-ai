from accounts.models import User

from visits.permissions import ClinicRolePermission


class CanRegisterPatient(ClinicRolePermission):
    """Front-desk and admin staff may register synthetic patients."""

    message = 'Your role may not register patients.'
    allowed_roles = frozenset({
        User.Role.ADMIN,
        User.Role.FRONT_DESK,
    })
