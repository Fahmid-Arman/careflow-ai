"""Operational analytics for the clinic dashboard.

Aggregates operational KPIs (queue load, wait times, override rate, flow-step
progress) for a single local day. This is operational analytics only, not
clinical or diagnostic reporting.
"""
from datetime import datetime, time, timedelta

from django.db.models import Avg, Count, Q
from django.utils import timezone

from catalog.models import ServiceLane
from visits.models import (
    DiagnosticStep, PatientVisit, QueueEntry, StaffOverride, WaitTimeEstimate,
)

TERMINAL_VISIT_STATUSES = (
    PatientVisit.Status.COMPLETED,
    PatientVisit.Status.CANCELLED,
)
IN_SERVICE_STATUSES = (
    PatientVisit.Status.CALLED,
    PatientVisit.Status.IN_SERVICE,
    PatientVisit.Status.IN_DIAGNOSTIC,
)
FLOW_STATUS_KEYS = {
    DiagnosticStep.Status.PENDING: 'pending',
    DiagnosticStep.Status.IN_PROGRESS: 'in_progress',
    DiagnosticStep.Status.DONE: 'done',
    DiagnosticStep.Status.SKIPPED: 'skipped',
    DiagnosticStep.Status.CANCELLED: 'cancelled',
}


class DashboardStatsService:
    """Compute clinic operational KPIs for a single day."""

    @staticmethod
    def _day_window(date):
        tz = timezone.get_current_timezone()
        start = timezone.make_aware(datetime.combine(date, time.min), tz)
        return start, start + timedelta(days=1)

    @staticmethod
    def _round(value):
        return round(float(value), 2)

    @classmethod
    def _percent(cls, part, whole):
        return cls._round(part / whole * 100) if whole else 0

    @classmethod
    def get_today_stats(cls, *, date=None, now=None):
        """Return a JSON-serializable KPI dictionary for ``date`` (today by default)."""
        if date is None:
            date = timezone.localdate(now)
        start, end = cls._day_window(date)

        day_visits = PatientVisit.objects.filter(
            arrival_time__gte=start, arrival_time__lt=end,
        )
        by_service_lane = cls._by_service_lane(day_visits)
        by_department = cls._by_department()
        overrides = cls._overrides(start, end)

        return {
            'date': date.isoformat(),
            'summary': cls._summary(
                day_visits, start, end, overrides['override_rate_percent'],
            ),
            'by_service_lane': by_service_lane,
            'by_department': by_department,
            'flow_steps': cls._flow_steps(start, end),
            'overrides': overrides,
            'busiest': cls._busiest(by_service_lane, by_department),
        }

    # ------------------------------------------------------------------
    # Sections
    # ------------------------------------------------------------------
    @classmethod
    def _summary(cls, day_visits, start, end, override_rate_percent):
        completed_visits = PatientVisit.objects.filter(
            Q(status=PatientVisit.Status.COMPLETED)
            & (
                Q(completed_at__gte=start, completed_at__lt=end)
                | Q(completed_at__isnull=True,
                    arrival_time__gte=start, arrival_time__lt=end)
            )
        ).count()
        cancelled_visits = PatientVisit.objects.filter(
            Q(status=PatientVisit.Status.CANCELLED)
            & (
                Q(cancelled_at__gte=start, cancelled_at__lt=end)
                | Q(cancelled_at__isnull=True,
                    arrival_time__gte=start, arrival_time__lt=end)
            )
        ).count()

        latest = cls._latest_estimates_for(day_visits)
        average_wait = (cls._round(
            sum(e.queue_wait_minutes for e in latest) / len(latest))
            if latest else 0)
        average_total = (cls._round(
            sum(e.total_minutes for e in latest) / len(latest))
            if latest else 0)

        return {
            'visits_today': day_visits.count(),
            'active_visits': day_visits.exclude(
                status__in=TERMINAL_VISIT_STATUSES).count(),
            'waiting_visits': day_visits.filter(
                status=PatientVisit.Status.WAITING).count(),
            'in_service_visits': day_visits.filter(
                status__in=IN_SERVICE_STATUSES).count(),
            'completed_visits': completed_visits,
            'cancelled_visits': cancelled_visits,
            'active_queue_entries': QueueEntry.objects.filter(
                state__in=QueueEntry.ACTIVE_STATES).count(),
            'emergency_waiting': day_visits.filter(
                status=PatientVisit.Status.WAITING,
                service_lane__code=ServiceLane.Code.EMERGENCY_ATTENTION,
            ).count(),
            'average_estimated_wait_minutes': average_wait,
            'average_total_estimated_minutes': average_total,
            'override_rate_percent': override_rate_percent,
        }

    @staticmethod
    def _latest_estimates_for(day_visits):
        """Return the most recent wait-time estimate per day visit."""
        visit_ids = list(day_visits.values_list('id', flat=True))
        if not visit_ids:
            return []
        latest = {}
        for estimate in (WaitTimeEstimate.objects
                         .filter(visit_id__in=visit_ids)
                         .order_by('visit_id', '-created_at')):
            latest.setdefault(estimate.visit_id, estimate)
        return list(latest.values())

    @classmethod
    def _by_service_lane(cls, day_visits):
        rows = (
            day_visits.filter(service_lane__isnull=False)
            .values('service_lane_id', 'service_lane__code', 'service_lane__name')
            .annotate(
                active=Count('id', filter=~Q(status__in=TERMINAL_VISIT_STATUSES)),
                waiting=Count('id', filter=Q(status=PatientVisit.Status.WAITING)),
                completed=Count('id', filter=Q(status=PatientVisit.Status.COMPLETED)),
                avg_priority=Avg('priority_score'),
            )
        )
        lanes = [
            {
                'service_lane_id': row['service_lane_id'],
                'code': row['service_lane__code'],
                'name': row['service_lane__name'],
                'active_visits': row['active'],
                'waiting_visits': row['waiting'],
                'completed_visits': row['completed'],
                'average_priority_score': cls._round(row['avg_priority'] or 0),
            }
            for row in rows
        ]
        lanes.sort(key=lambda item: (-item['active_visits'], item['code']))
        return lanes

    @classmethod
    def _by_department(cls):
        rows = (
            QueueEntry.objects.filter(state__in=QueueEntry.ACTIVE_STATES)
            .values('department_id', 'department__code', 'department__name',
                    'department__parallel_capacity')
            .annotate(
                active=Count('id'),
                waiting=Count('id', filter=Q(state=QueueEntry.State.QUEUED)),
                in_service=Count('id', filter=Q(state=QueueEntry.State.IN_SERVICE)),
            )
        )
        departments = []
        for row in rows:
            capacity = row['department__parallel_capacity'] or 1
            active = row['active']
            departments.append({
                'department_id': row['department_id'],
                'code': row['department__code'],
                'name': row['department__name'],
                'active_queue_entries': active,
                'waiting_entries': row['waiting'],
                'in_service_entries': row['in_service'],
                'parallel_capacity': capacity,
                'load_ratio': cls._round(active / capacity),
                'is_overloaded': active > capacity,
            })
        departments.sort(
            key=lambda item: (-item['active_queue_entries'], item['code']))
        return departments

    @classmethod
    def _flow_steps(cls, start, end):
        counts = {key: 0 for key in FLOW_STATUS_KEYS.values()}
        rows = (
            DiagnosticStep.objects
            .filter(flow_plan__visit__arrival_time__gte=start,
                    flow_plan__visit__arrival_time__lt=end)
            .values('status')
            .annotate(count=Count('id'))
        )
        for row in rows:
            key = FLOW_STATUS_KEYS.get(row['status'])
            if key is not None:
                counts[key] = row['count']
        return counts

    @classmethod
    def _overrides(cls, start, end):
        day_overrides = StaffOverride.objects.filter(
            created_at__gte=start, created_at__lt=end,
        )
        total = day_overrides.count()
        overridden = day_overrides.filter(
            decision_type=StaffOverride.DecisionType.OVERRIDE_RECOMMENDATION).count()
        by_type = [
            {'override_type': row['override_type'], 'count': row['count']}
            for row in day_overrides.values('override_type')
            .annotate(count=Count('id'))
            .order_by('-count', 'override_type')
        ]
        return {
            'total_decisions': total,
            'accepted': day_overrides.filter(
                decision_type=StaffOverride.DecisionType.ACCEPT_RECOMMENDATION).count(),
            'overridden': overridden,
            'applied': day_overrides.filter(applied=True).count(),
            'override_rate_percent': cls._percent(overridden, total),
            'by_type': by_type,
        }

    @staticmethod
    def _busiest(by_service_lane, by_department):
        department = None
        if by_department:
            top = by_department[0]
            department = {
                'department_id': top['department_id'],
                'code': top['code'],
                'name': top['name'],
                'active_queue_entries': top['active_queue_entries'],
            }
        service_lane = None
        if by_service_lane and by_service_lane[0]['active_visits'] > 0:
            top = by_service_lane[0]
            service_lane = {
                'service_lane_id': top['service_lane_id'],
                'code': top['code'],
                'name': top['name'],
                'active_visits': top['active_visits'],
            }
        return {'department': department, 'service_lane': service_lane}
