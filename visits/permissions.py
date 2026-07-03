from rest_framework.permissions import BasePermission

from accounts.models import User

from .models import DiagnosticStep, StaffOverride

Role = User.Role
StepType = DiagnosticStep.StepType
OverrideType = StaffOverride.OverrideType

# Every clinic staff role.
CLINIC_ROLES = frozenset({
    Role.ADMIN,
    Role.FRONT_DESK,
    Role.TRIAGE_NURSE,
    Role.PROVIDER,
    Role.DIAGNOSTIC_STAFF,
})

# Step types a provider may act on.
PROVIDER_STEP_TYPES = frozenset({
    StepType.DOCTOR_REVIEW,
    StepType.DOCTOR_CONSULTATION,
    StepType.EMERGENCY_DESK,
    StepType.URGENT_REVIEW,
})

# Step types diagnostic/operations staff may act on.
DIAGNOSTIC_STAFF_STEP_TYPES = frozenset({
    StepType.REGISTRATION,
    StepType.PAYMENT,
    StepType.SAMPLE_COLLECTION,
    StepType.IMAGING,
    StepType.REPORT_COLLECTION,
    StepType.PHARMACY,
    StepType.ADMIN_BILLING,
})

# Which roles may create each override type.
OVERRIDE_TYPE_ROLES = {
    OverrideType.LANE_CLASSIFICATION: frozenset({Role.ADMIN, Role.TRIAGE_NURSE}),
    OverrideType.PRIORITY_SCORE:      frozenset({Role.ADMIN, Role.TRIAGE_NURSE}),
    OverrideType.WAIT_TIME_ESTIMATE:  frozenset({
        Role.ADMIN, Role.FRONT_DESK, Role.TRIAGE_NURSE, Role.DIAGNOSTIC_STAFF,
    }),
    OverrideType.FLOW_PLAN:           frozenset({
        Role.ADMIN, Role.TRIAGE_NURSE, Role.PROVIDER, Role.DIAGNOSTIC_STAFF,
    }),
    OverrideType.STEP_STATUS:         frozenset({
        Role.ADMIN, Role.PROVIDER, Role.DIAGNOSTIC_STAFF,
    }),
    OverrideType.ROUTING:             frozenset({Role.ADMIN, Role.TRIAGE_NURSE}),
}


# ---------------------------------------------------------------------------
# Step-type helpers (shared by the step-advance endpoint and STEP_STATUS
# overrides so both enforce the same rules).
# ---------------------------------------------------------------------------
def role_may_act_on_step_type(role, step_type):
    """Return True if the role's duties cover this step type."""
    if role == Role.ADMIN:
        return True
    if role == Role.PROVIDER:
        return step_type in PROVIDER_STEP_TYPES
    if role == Role.DIAGNOSTIC_STAFF:
        return step_type in DIAGNOSTIC_STAFF_STEP_TYPES
    return False


def role_may_advance_step(user, step):
    """Return True if the user may advance this specific step.

    Extends the step-type rule with a provider-ownership check: a provider may
    only advance a step whose visit is unassigned or assigned to that provider.
    """
    role = user.role
    if not role_may_act_on_step_type(role, step.step_type):
        return False
    if role == Role.PROVIDER:
        assigned = step.flow_plan.visit.assigned_provider
        return assigned is None or assigned.user_id == user.id
    return True


def resolve_override_step(validated_data):
    """Resolve the step referenced by a STEP_STATUS override, or None.

    Prefers the related_step relation, then a step_id in staff_decision.
    Returns None when the step cannot be resolved so the service layer can
    raise a clear validation error (400) rather than a permission error.
    """
    step = validated_data.get('related_step')
    if step is not None:
        return step
    decision = validated_data.get('staff_decision') or {}
    step_id = decision.get('step_id') if isinstance(decision, dict) else None
    if step_id is None:
        return None
    return DiagnosticStep.objects.filter(pk=step_id).first()


# ---------------------------------------------------------------------------
# Permission classes
# ---------------------------------------------------------------------------
class ClinicRolePermission(BasePermission):
    """Base permission: allow authenticated users whose role is allowed.

    Subclasses set ``allowed_roles``. Anonymous users and roles outside the
    set are denied. Object-level rules are added by overriding
    has_object_permission.
    """

    message = 'Your role may not perform this action.'
    allowed_roles = frozenset()

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and getattr(user, 'role', None) in self.allowed_roles
        )


class IsClinicStaff(ClinicRolePermission):
    """Allow any clinic staff role (used for read-only clinic endpoints)."""

    allowed_roles = CLINIC_ROLES


class CanClassifyVisit(ClinicRolePermission):
    allowed_roles = frozenset({Role.ADMIN, Role.FRONT_DESK, Role.TRIAGE_NURSE})


class CanRegisterVisit(ClinicRolePermission):
    """Front-desk and admin staff may create patient visits."""

    message = 'Your role may not register visits.'
    allowed_roles = frozenset({Role.ADMIN, Role.FRONT_DESK})


class CanMarkVisitWaiting(ClinicRolePermission):
    """Intake and triage staff may move a visit into the waiting queue."""

    message = 'Your role may not queue visits.'
    allowed_roles = frozenset({
        Role.ADMIN, Role.FRONT_DESK, Role.TRIAGE_NURSE,
    })


class CanRecalculatePriority(ClinicRolePermission):
    allowed_roles = frozenset({Role.ADMIN, Role.TRIAGE_NURSE})


class CanEstimateWaitTime(ClinicRolePermission):
    allowed_roles = frozenset({
        Role.ADMIN, Role.FRONT_DESK, Role.TRIAGE_NURSE, Role.DIAGNOSTIC_STAFF,
    })


class CanGenerateFlowPlan(ClinicRolePermission):
    allowed_roles = frozenset({Role.ADMIN, Role.TRIAGE_NURSE, Role.DIAGNOSTIC_STAFF})


class CanAdvanceDiagnosticStep(ClinicRolePermission):
    """View-level gate plus an object-level step-type/ownership check."""

    allowed_roles = frozenset({Role.ADMIN, Role.PROVIDER, Role.DIAGNOSTIC_STAFF})

    def has_object_permission(self, request, view, step):
        return role_may_advance_step(request.user, step)


class CanCreateStaffOverride(BasePermission):
    """Allow override creation when the role may use the requested type.

    A missing or unknown override_type is allowed through so the serializer
    returns a 400 for the bad payload rather than a misleading 403. STEP_STATUS
    step-type ownership is enforced separately in the view.
    """

    message = 'Your role may not create this type of override.'

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated
                and getattr(user, 'role', None) in CLINIC_ROLES):
            return False
        allowed = OVERRIDE_TYPE_ROLES.get(request.data.get('override_type'))
        if allowed is None:
            return True
        return user.role in allowed
