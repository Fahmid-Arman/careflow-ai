"""
audit/utils.py
--------------
Simple helper function for recording system actions in the AuditLog table.

Usage:
    from audit.utils import log_action

    log_action(
        actor=request.user,
        action='VISIT_CLASSIFIED',
        target=visit,
        description='Visit CFV-000001 classified into the emergency lane.',
    )
"""
from .models import AuditLog


def log_action(actor, action, target=None, description='', metadata=None):
    """
    Creates and returns an AuditLog entry.

    Args:
        actor       : User instance or None (None = system-generated action).
        action      : str — short identifier, e.g. 'VISIT_CLASSIFIED'.
        target      : Model instance or None — the object the action was performed on.
        description : str — human-readable explanation (optional).
        metadata    : dict or None — extra context to store as JSON (optional).

    Returns:
        AuditLog instance
    """
    if metadata is None:
        metadata = {}

    target_model = ''
    target_id    = None

    if target is not None:
        target_model = target.__class__.__name__
        target_id    = target.pk

    return AuditLog.objects.create(
        actor        = actor,
        action       = action,
        target_model = target_model,
        target_id    = target_id,
        description  = description,
        metadata     = metadata,
    )
