"""Service layer for patient visits and queue entries.

Visit creation, code generation, queue-entry creation, and status transitions
live here so the business logic stays in one testable place and model
``save()`` remains simple. Priority scoring is intentionally not implemented in
this phase; priority scores stay at their default of 0 unless supplied.
"""
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import PatientVisit, QueueEntry

VISIT_CODE_PREFIX = 'CFV'
VISIT_CODE_PADDING = 6


class VisitService:
    """Create visits and queue entries and perform basic status transitions."""

    @staticmethod
    def generate_visit_code():
        """Return the next sequential visit code, e.g. ``CFV-000001``.

        Deterministic and sequential: reads the highest existing code and
        increments it, falling back to a count-based number if a stored code is
        not in the expected format. Returns ``CFV-000001`` for an empty table.
        """
        prefix = f'{VISIT_CODE_PREFIX}-'
        last_code = (
            PatientVisit.objects
            .filter(visit_code__startswith=prefix)
            .order_by('-visit_code')
            .values_list('visit_code', flat=True)
            .first()
        )
        if last_code is None:
            next_number = 1
        else:
            suffix = last_code[len(prefix):]
            try:
                next_number = int(suffix) + 1
            except ValueError:
                next_number = PatientVisit.objects.count() + 1
        return f'{VISIT_CODE_PREFIX}-{next_number:0{VISIT_CODE_PADDING}d}'

    @classmethod
    def create_visit(cls, *, patient, visit_type, chief_complaint_text,
                     urgency_hint=PatientVisit.UrgencyHint.UNKNOWN,
                     risk_flag=False, service_lane=None, department=None,
                     assigned_provider=None, created_by=None,
                     arrival_time=None, visit_code=None):
        """Create and return a validated ``PatientVisit``.

        Resolves ``department`` from the service lane's default department, then
        from the assigned provider's department, when it is not supplied. A
        provider/department mismatch fails validation. Runs full validation
        before saving.
        """
        if department is None and service_lane is not None:
            department = service_lane.default_department
        if department is None and assigned_provider is not None:
            department = assigned_provider.department

        visit = PatientVisit(
            visit_code=visit_code or cls.generate_visit_code(),
            patient=patient,
            visit_type=visit_type,
            chief_complaint_text=chief_complaint_text,
            urgency_hint=urgency_hint,
            risk_flag=risk_flag,
            service_lane=service_lane,
            department=department,
            assigned_provider=assigned_provider,
            created_by=created_by,
        )
        if arrival_time is not None:
            visit.arrival_time = arrival_time
        visit.full_clean()
        visit.save()
        return visit

    @classmethod
    def create_queue_entry_for_visit(cls, *, visit, department=None,
                                     service_lane=None, assigned_provider=None,
                                     priority_score=None):
        """Create and return a validated ``QueueEntry`` for a visit.

        Falls back to the visit's department, service lane, assigned provider,
        and priority score when those are not supplied. A department must be
        resolvable, and the visit must not already have an active queue entry in
        that department.
        """
        if department is None:
            department = visit.department
        if service_lane is None:
            service_lane = visit.service_lane
        if assigned_provider is None:
            assigned_provider = visit.assigned_provider
        if priority_score is None:
            priority_score = visit.priority_score

        if department is None:
            raise ValidationError('A department is required to create a queue entry.')

        active_exists = QueueEntry.objects.filter(
            visit=visit,
            department=department,
            state__in=QueueEntry.ACTIVE_STATES,
        ).exists()
        if active_exists:
            raise ValidationError(
                'This visit already has an active queue entry in this department.'
            )

        entry = QueueEntry(
            visit=visit,
            department=department,
            service_lane=service_lane,
            assigned_provider=assigned_provider,
            priority_score=priority_score,
        )
        entry.full_clean()
        entry.save()
        return entry

    @classmethod
    def mark_visit_waiting(cls, *, visit, department=None, service_lane=None,
                           assigned_provider=None):
        """Move a visit to WAITING and create its queue entry atomically.

        Returns a ``(visit, queue_entry)`` tuple. The started/completed/
        cancelled timestamps are left unset. If the queue entry cannot be
        created, the status change is rolled back.
        """
        with transaction.atomic():
            visit.status = PatientVisit.Status.WAITING
            visit.full_clean()
            visit.save()
            entry = cls.create_queue_entry_for_visit(
                visit=visit,
                department=department,
                service_lane=service_lane,
                assigned_provider=assigned_provider,
            )
        return visit, entry
