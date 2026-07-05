"""Synthetic clinic demo data for CareFlow AI.

All data created here is fictional: synthetic patient names, fake phone
numbers, and invented operational scenarios. Nothing here represents a real
person, a real hospital, or a real medical record. This is separate from the
legacy `seed_demo_data` command, which seeds the old student-support domain
and must keep working unmodified.

Demo records use stable, prefixed identifiers (usernames starting with
`cf_`, patient codes starting with `CFP-DEMO-`, visit codes starting with
`CFV-DEMO-`) so the seed is idempotent and, on reset, only touches its own
records.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from catalog.models import Department, Provider, ServiceLane
from patients.models import Patient
from patients.services import PatientService
from visits.models import (
    ClassificationResult, DiagnosticStep, PatientVisit, QueueEntry,
    StaffOverride, VisitFlowPlan, WaitTimeEstimate,
)
from visits.services import (
    ClassificationService, DiagnosticFlowService, OverrideService,
    PriorityQueueService, VisitService, WaitTimeService,
)

User = get_user_model()

DEMO_PASSWORD = 'careflow-demo-123'
PATIENT_CODE_PREFIX = 'CFP-DEMO-'
VISIT_CODE_PREFIX = 'CFV-DEMO-'


class ClinicDemoDataService:
    """Create or refresh a stable, idempotent synthetic clinic demo dataset."""

    # (username, role, first_name, last_name)
    USERS = [
        ('cf_admin', 'ADMIN', 'Demo', 'Admin'),
        ('cf_frontdesk', 'FRONT_DESK', 'Demo', 'FrontDesk'),
        ('cf_triage', 'TRIAGE_NURSE', 'Demo', 'Triage'),
        ('cf_provider_1', 'PROVIDER', 'Demo', 'ProviderOne'),
        ('cf_provider_2', 'PROVIDER', 'Demo', 'ProviderTwo'),
        ('cf_diagnostic', 'DIAGNOSTIC_STAFF', 'Demo', 'Diagnostic'),
    ]

    # (code, name, base_service_minutes, parallel_capacity)
    DEPARTMENTS = [
        ('GENERAL_MED', 'General Medicine', 12, 2),
        ('EMERGENCY', 'Emergency Desk', 15, 1),
        ('DIAGNOSTICS', 'Diagnostics', 10, 3),
        ('REPORT_REVIEW', 'Report Review', 8, 2),
        ('ADMIN_BILLING', 'Admin/Billing', 7, 2),
        ('PHARMACY', 'Pharmacy', 8, 1),
    ]

    # (code, name, default_department_code, base_priority, base_service_minutes,
    #  requires_diagnostic_flow)
    #
    # requires_diagnostic_flow is True only for lanes whose operational flow
    # template includes a sample/imaging/report-collection step (DIAGNOSTIC_TEST,
    # REPORT_REVIEW). EMERGENCY_ATTENTION has its own urgent-review/emergency-desk
    # flow but no diagnostic step, so it is False.
    LANES = [
        (ServiceLane.Code.EMERGENCY_ATTENTION, 'Emergency Attention',
         'EMERGENCY', 100, 15, False),
        (ServiceLane.Code.GENERAL_CONSULTATION, 'General Consultation',
         'GENERAL_MED', 45, 12, False),
        (ServiceLane.Code.FOLLOW_UP_VISIT, 'Follow-up Visit',
         'GENERAL_MED', 50, 10, False),
        (ServiceLane.Code.DIAGNOSTIC_TEST, 'Diagnostic Test',
         'DIAGNOSTICS', 55, 10, True),
        (ServiceLane.Code.REPORT_REVIEW, 'Report Review',
         'REPORT_REVIEW', 40, 8, True),
        (ServiceLane.Code.MEDICATION_REFILL, 'Medication Refill',
         'PHARMACY', 30, 8, False),
        (ServiceLane.Code.ADMIN_BILLING_HELP, 'Admin/Billing Help',
         'ADMIN_BILLING', 20, 7, False),
    ]

    # (code_suffix, full_name, age, sex, phone, risk_flag)
    # Synthetic modern Dhaka clinic patients. Names are fabricated for workflow
    # simulation and do not represent real people.
    PATIENTS = [
        ('001', 'Zara Rahman', 34, Patient.Sex.FEMALE, '01000000001', True),
        ('002', 'Armaan Chowdhury', 45, Patient.Sex.MALE, '01000000002', False),
        ('003', 'Nadia Karim', 29, Patient.Sex.FEMALE, '01000000003', True),
        ('004', 'Rayan Ahmed', 52, Patient.Sex.MALE, '01000000004', False),
        ('005', 'Inaya Hossain', 38, Patient.Sex.FEMALE, '01000000005', False),
        ('006', 'Saif Rahman', 61, Patient.Sex.MALE, '01000000006', False),
        ('007', 'Aaliyah Khan', 27, Patient.Sex.FEMALE, '01000000007', False),
        ('008', 'Zayan Mahmood', 40, Patient.Sex.MALE, '01000000008', False),
        ('009', 'Naira Islam', 33, Patient.Sex.FEMALE, '01000000009', False),
        ('010', 'Rayhan Siddiq', 48, Patient.Sex.MALE, '01000000010', False),
    ]

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    @classmethod
    def seed(cls, reset=False, stdout=None):
        """Create or refresh the synthetic clinic demo dataset.

        Idempotent: safe to run repeatedly. Returns a summary dict of
        created/existing counts per object type.
        """
        def log(message):
            if stdout is not None:
                stdout.write(message + '\n')

        with transaction.atomic():
            if reset:
                cls._reset(log)

            counts = {
                'users': {'created': 0, 'existing': 0},
                'departments': {'created': 0, 'existing': 0},
                'lanes': {'created': 0, 'existing': 0},
                'providers': {'created': 0, 'existing': 0},
                'patients': {'created': 0, 'existing': 0},
                'visits': {'created': 0, 'existing': 0},
                'queue_entries': {'created': 0, 'existing': 0},
                'classifications': {'created': 0, 'existing': 0},
                'wait_estimates': {'created': 0, 'existing': 0},
                'flow_plans': {'created': 0, 'existing': 0},
                'overrides': {'created': 0, 'existing': 0},
            }

            log('Seeding clinic staff users...')
            users = cls._seed_users(counts)

            log('Seeding departments...')
            departments = cls._seed_departments(counts)

            log('Seeding service lanes...')
            cls._seed_lanes(counts, departments)

            log('Seeding providers...')
            cls._seed_providers(counts, users, departments)

            log('Seeding synthetic patients...')
            patients = cls._seed_patients(counts)

            log('Seeding patient visits and clinic workflow...')
            visits = cls._seed_visits(counts, patients, users, departments)

            log('Seeding staff overrides...')
            cls._seed_overrides(counts, visits, users)

        return counts

    # ------------------------------------------------------------------
    # Reset (conservative, identifiable-records-only)
    # ------------------------------------------------------------------
    @staticmethod
    def _reset(log):
        """Delete only this service's own demo records, by stable prefix.

        Deletes PatientVisit rows whose visit_code starts with the demo
        prefix; every workflow record (QueueEntry, ClassificationResult,
        WaitTimeEstimate, VisitFlowPlan/DiagnosticStep, StaffOverride) is
        FK-CASCADE from PatientVisit and is removed automatically. Then
        deletes Patient rows with the demo patient-code prefix, and Provider
        rows for the two known demo provider usernames.

        Users, Departments, and ServiceLanes are deliberately NOT deleted:
        they are stable reference/config data reused safely across runs, and
        deleting them risks orphaning unrelated data. This keeps reset
        strictly limited to transactional demo data.
        """
        visit_qs = PatientVisit.objects.filter(
            visit_code__startswith=VISIT_CODE_PREFIX)
        visit_count = visit_qs.count()
        visit_qs.delete()

        patient_qs = Patient.objects.filter(
            patient_code__startswith=PATIENT_CODE_PREFIX)
        patient_count = patient_qs.count()
        patient_qs.delete()

        provider_usernames = [
            username for username, role, *_ in ClinicDemoDataService.USERS
            if role == 'PROVIDER'
        ]
        provider_qs = Provider.objects.filter(
            user__username__in=provider_usernames)
        provider_count = provider_qs.count()
        provider_qs.delete()

        log(
            f'Reset: removed {visit_count} demo visit(s) (with cascaded '
            f'workflow records), {patient_count} demo patient(s), '
            f'{provider_count} provider(s).'
        )

    # ------------------------------------------------------------------
    # Reference data
    # ------------------------------------------------------------------
    @classmethod
    def _seed_users(cls, counts):
        users = {}
        for username, role, first_name, last_name in cls.USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'role': role,
                    'email': f'{username}@careflow-demo.local',
                    'first_name': first_name,
                    'last_name': last_name,
                },
            )
            user.set_password(DEMO_PASSWORD)
            user.save()
            users[username] = user
            counts['users']['created' if created else 'existing'] += 1
        return users

    @classmethod
    def _seed_departments(cls, counts):
        departments = {}
        for code, name, minutes, capacity in cls.DEPARTMENTS:
            dept, created = Department.objects.get_or_create(
                code=code,
                defaults={
                    'name': name,
                    'base_service_minutes': minutes,
                    'parallel_capacity': capacity,
                },
            )
            departments[code] = dept
            counts['departments']['created' if created else 'existing'] += 1
        return departments

    @classmethod
    def _seed_lanes(cls, counts, departments):
        lanes = {}
        for code, name, dept_code, priority, minutes, needs_flow in cls.LANES:
            lane, created = ServiceLane.objects.get_or_create(
                code=code,
                defaults={
                    'name': name,
                    'default_department': departments[dept_code],
                    'base_priority': priority,
                    'base_service_minutes': minutes,
                    'requires_diagnostic_flow': needs_flow,
                },
            )
            lanes[code] = lane
            counts['lanes']['created' if created else 'existing'] += 1
        return lanes

    @classmethod
    def _seed_providers(cls, counts, users, departments):
        provider_specs = [
            ('cf_provider_1', 'GENERAL_MED', 'Dr. Ayaan Rahman',
             'General Medicine', 12),
            ('cf_provider_2', 'EMERGENCY', 'Dr. Nusaybah Karim',
             'Emergency Desk', 15),
        ]
        providers = {}
        for username, dept_code, display_name, specialization, minutes in provider_specs:
            provider, created = Provider.objects.get_or_create(
                user=users[username],
                defaults={
                    'department': departments[dept_code],
                    'display_name': display_name,
                    'specialization_label': specialization,
                    'average_consultation_minutes': minutes,
                },
            )
            providers[username] = provider
            counts['providers']['created' if created else 'existing'] += 1
        return providers

    @classmethod
    def _seed_patients(cls, counts):
        patients = []
        for suffix, full_name, age, sex, phone, risk_flag in cls.PATIENTS:
            code = f'{PATIENT_CODE_PREFIX}{suffix}'
            patient = Patient.objects.filter(patient_code=code).first()
            if patient is None:
                patient = PatientService.create_patient(
                    full_name=full_name, age=age, sex=sex, phone=phone,
                    risk_flag=risk_flag,
                    notes='Synthetic demo patient for CareFlow AI.',
                    patient_code=code,
                )
                counts['patients']['created'] += 1
            else:
                counts['patients']['existing'] += 1
            patients.append(patient)
        return patients

    # ------------------------------------------------------------------
    # Visits and clinic workflow
    # ------------------------------------------------------------------
    @classmethod
    def _seed_visits(cls, counts, patients, users, departments):
        now = timezone.now()
        p = {suffix: patients[i] for i, (suffix, *_rest) in
             enumerate(cls.PATIENTS)}

        # (suffix, patient_suffix, complaint, risk_flag, arrival_offset_minutes)
        #
        # Arrival offsets are staggered so seeded queues and visit lists show
        # realistic, distinct times. The emergency visit keeps the largest
        # offset: priority adds only minutes_waited // 2, so non-emergency
        # visits (lane base <= 55, offsets <= 40) can never overtake the
        # emergency lane's base-100, tier-0 score.
        specs = [
            ('001', '001', 'Chest pain and breathing difficulty', True, 55),
            ('002', '002', 'General consultation for routine concern', False, 40),
            ('003', '003', 'Follow up visit requested', True, 36),
            ('004', '004', 'Blood test and sample collection', False, 31),
            ('005', '005', 'Review report result', False, 27),
            ('006', '006', 'Medication refill request', False, 22),
            ('007', '007', 'Billing and receipt issue', False, 18),
            ('008', '008', 'General consultation for routine concern', False, 14),
            ('009', '009', 'Billing and receipt issue', False, 9),
            ('010', '010', 'General consultation for routine concern', False, 5),
        ]

        visits = {}
        for suffix, patient_suffix, complaint, risk_flag, offset in specs:
            code = f'{VISIT_CODE_PREFIX}{suffix}'
            visit = PatientVisit.objects.filter(visit_code=code).first()
            if visit is None:
                visit = VisitService.create_visit(
                    patient=p[patient_suffix],
                    visit_type=PatientVisit.VisitType.WALK_IN,
                    chief_complaint_text=complaint,
                    risk_flag=risk_flag,
                    arrival_time=now - timedelta(minutes=offset),
                    visit_code=code,
                )
                counts['visits']['created'] += 1
            else:
                counts['visits']['existing'] += 1
            visits[suffix] = visit

        cls._classify_and_queue(counts, visits)
        cls._recalculate_priorities(visits)
        cls._estimate_wait_times(counts, visits)
        cls._generate_flow_plans(counts, visits, users, departments)
        return visits

    @classmethod
    def _classify_and_queue(cls, counts, visits):
        # Waiting scenarios: classify, then move to WAITING with a queue entry.
        waiting_suffixes = ('001', '002', '003', '005', '006', '007')
        for suffix in waiting_suffixes:
            visit = visits[suffix]
            if not ClassificationResult.objects.filter(visit=visit).exists():
                ClassificationService.classify_visit(visit)
                counts['classifications']['created'] += 1
            else:
                counts['classifications']['existing'] += 1
            visit.refresh_from_db()

            if not QueueEntry.objects.filter(
                    visit=visit, state__in=QueueEntry.ACTIVE_STATES).exists():
                _, entry = VisitService.mark_visit_waiting(visit=visit)
                cls._align_enqueued_at(entry, visit)
                counts['queue_entries']['created'] += 1
            else:
                counts['queue_entries']['existing'] += 1

        # Diagnostic test visit: classify, queue, then advance into IN_DIAGNOSTIC
        # via the flow plan (handled in _generate_flow_plans).
        for suffix in ('004', '008', '009', '010'):
            visit = visits[suffix]
            if not ClassificationResult.objects.filter(visit=visit).exists():
                ClassificationService.classify_visit(visit)
                counts['classifications']['created'] += 1
            else:
                counts['classifications']['existing'] += 1
            visit.refresh_from_db()

        # Visit 004 (diagnostic) and 010 (in-service) get an explicit queue
        # entry; 008/009 are completed/cancelled through their flow plans and
        # do not keep an active queue entry.
        visit_004 = visits['004']
        if not QueueEntry.objects.filter(
                visit=visit_004, state__in=QueueEntry.ACTIVE_STATES).exists():
            entry = VisitService.create_queue_entry_for_visit(visit=visit_004)
            entry.state = QueueEntry.State.CALLED
            entry.called_at = timezone.now()
            entry.enqueued_at = cls._enqueued_time_for(visit_004)
            entry.full_clean()
            entry.save()
            counts['queue_entries']['created'] += 1
        else:
            counts['queue_entries']['existing'] += 1

    @staticmethod
    def _enqueued_time_for(visit):
        """Queue-join time aligned with the visit's staggered arrival.

        Patients join the queue shortly after arriving, so seeded queue
        timestamps look realistic instead of all sharing the seed-run moment.
        Priority scoring is unaffected: it derives waiting time from the
        visit's ``arrival_time``, never from ``enqueued_at``.
        """
        return visit.arrival_time + timedelta(minutes=2)

    @classmethod
    def _align_enqueued_at(cls, entry, visit):
        entry.enqueued_at = cls._enqueued_time_for(visit)
        entry.save(update_fields=['enqueued_at'])

    @classmethod
    def _recalculate_priorities(cls, visits):
        # Recalculation only updates fields on existing rows; safe to repeat
        # every run without affecting idempotency counts.
        for suffix in ('001', '002', '003', '004', '005', '006', '007'):
            PriorityQueueService.recalculate_visit_priority(visits[suffix])

    @classmethod
    def _estimate_wait_times(cls, counts, visits):
        for suffix in ('001', '002', '003', '004', '005', '006', '007'):
            visit = visits[suffix]
            if not WaitTimeEstimate.objects.filter(visit=visit).exists():
                WaitTimeService.estimate_wait_time(visit)
                counts['wait_estimates']['created'] += 1
            else:
                counts['wait_estimates']['existing'] += 1

    @classmethod
    def _generate_flow_plans(cls, counts, visits, users, departments):
        now = timezone.now()

        # 002: general consultation, waiting — plan generated, no steps advanced.
        cls._ensure_flow_plan(counts, visits['002'])

        # 005: report review, waiting — plan generated, no steps advanced.
        cls._ensure_flow_plan(counts, visits['005'])

        # 004: diagnostic test — registration completed, sample collection
        # in progress, which moves the visit into IN_DIAGNOSTIC.
        plan_004 = cls._ensure_flow_plan(counts, visits['004'])
        if plan_004 is not None:
            registration = plan_004.steps.get(
                step_type=DiagnosticStep.StepType.REGISTRATION)
            DiagnosticFlowService.advance_step(
                registration, DiagnosticStep.Status.IN_PROGRESS, now=now)
            DiagnosticFlowService.advance_step(
                registration, DiagnosticStep.Status.DONE, now=now)
            sample = plan_004.steps.get(
                step_type=DiagnosticStep.StepType.SAMPLE_COLLECTION)
            DiagnosticFlowService.advance_step(
                sample, DiagnosticStep.Status.IN_PROGRESS, now=now)

        # 008: general consultation, completed — both steps done.
        plan_008 = cls._ensure_flow_plan(counts, visits['008'])
        if plan_008 is not None:
            for step in plan_008.steps.order_by('sequence'):
                DiagnosticFlowService.advance_step(
                    step, DiagnosticStep.Status.IN_PROGRESS, now=now)
                DiagnosticFlowService.advance_step(
                    step, DiagnosticStep.Status.DONE, now=now)

        # 009: admin/billing, cancelled — both steps cancelled directly.
        plan_009 = cls._ensure_flow_plan(counts, visits['009'])
        if plan_009 is not None:
            for step in plan_009.steps.order_by('sequence'):
                DiagnosticFlowService.advance_step(
                    step, DiagnosticStep.Status.CANCELLED, now=now)

        # 010: general consultation, in service, assigned to provider 1.
        visit_010 = visits['010']
        provider_1 = Provider.objects.filter(user=users['cf_provider_1']).first()
        if provider_1 is not None and visit_010.assigned_provider_id is None:
            visit_010.assigned_provider = provider_1
            visit_010.department = provider_1.department
            visit_010.full_clean()
            visit_010.save()
        plan_010 = cls._ensure_flow_plan(counts, visit_010)
        if plan_010 is not None:
            registration = plan_010.steps.get(
                step_type=DiagnosticStep.StepType.REGISTRATION)
            DiagnosticFlowService.advance_step(
                registration, DiagnosticStep.Status.IN_PROGRESS, now=now)
            DiagnosticFlowService.advance_step(
                registration, DiagnosticStep.Status.DONE, now=now)
            consult = plan_010.steps.get(
                step_type=DiagnosticStep.StepType.DOCTOR_CONSULTATION)
            DiagnosticFlowService.advance_step(
                consult, DiagnosticStep.Status.IN_PROGRESS, now=now)

            entry = QueueEntry.objects.filter(
                visit=visit_010, state__in=QueueEntry.ACTIVE_STATES).first()
            if entry is None:
                entry = VisitService.create_queue_entry_for_visit(
                    visit=visit_010, assigned_provider=provider_1,
                )
            entry.state = QueueEntry.State.IN_SERVICE
            entry.assigned_provider = provider_1
            if entry.started_at is None:
                entry.started_at = now
            entry.full_clean()
            entry.save()

    @staticmethod
    def _ensure_flow_plan(counts, visit):
        """Generate a visit's flow plan only if one does not already exist."""
        existing = VisitFlowPlan.objects.filter(visit=visit).first()
        if existing is not None:
            counts['flow_plans']['existing'] += 1
            return None  # signal "already handled" so steps aren't re-advanced
        plan = DiagnosticFlowService.generate_flow_plan(visit)
        counts['flow_plans']['created'] += 1
        return plan

    # ------------------------------------------------------------------
    # Staff overrides
    # ------------------------------------------------------------------
    @classmethod
    def _seed_overrides(cls, counts, visits, users):
        OT = StaffOverride.OverrideType
        DT = StaffOverride.DecisionType

        cls._ensure_override(
            counts, visit=visits['002'], staff=users['cf_triage'],
            override_type=OT.LANE_CLASSIFICATION,
            decision_type=DT.ACCEPT_RECOMMENDATION,
            build_snapshots=cls._accept_lane_snapshots,
            reason=(
                'Reviewed at the front desk and confirmed the suggested '
                'general consultation routing is correct.'
            ),
        )

        cls._ensure_override(
            counts, visit=visits['003'], staff=users['cf_triage'],
            override_type=OT.PRIORITY_SCORE,
            decision_type=DT.OVERRIDE_RECOMMENDATION,
            build_snapshots=cls._priority_override_snapshots,
            reason=(
                'Patient reported worsening symptoms at the front desk; '
                'raising priority for earlier review.'
            ),
        )

        cls._ensure_override(
            counts, visit=visits['006'], staff=users['cf_frontdesk'],
            override_type=OT.WAIT_TIME_ESTIMATE,
            decision_type=DT.OVERRIDE_RECOMMENDATION,
            build_snapshots=cls._wait_time_override_snapshots,
            reason=(
                'Pharmacy counter reported a longer queue than the system '
                'estimate; updating the wait time manually.'
            ),
        )

        cls._ensure_override(
            counts, visit=visits['004'], staff=users['cf_diagnostic'],
            override_type=OT.STEP_STATUS,
            decision_type=DT.OVERRIDE_RECOMMENDATION,
            build_snapshots=cls._step_status_override_snapshots,
            reason=(
                'Payment was already settled during registration; skipping '
                'the duplicate payment step.'
            ),
        )

    @classmethod
    def _ensure_override(cls, counts, *, visit, staff, override_type,
                         decision_type, build_snapshots, reason):
        if StaffOverride.objects.filter(
                visit=visit, override_type=override_type).exists():
            counts['overrides']['existing'] += 1
            return
        system_recommendation, staff_decision, related = build_snapshots(visit)
        OverrideService.record_decision(
            visit=visit, staff=staff, override_type=override_type,
            decision_type=decision_type,
            system_recommendation=system_recommendation,
            staff_decision=staff_decision, reason=reason,
            apply_decision=True, **related,
        )
        counts['overrides']['created'] += 1

    @staticmethod
    def _accept_lane_snapshots(visit):
        classification = ClassificationResult.objects.filter(
            visit=visit, is_current=True).first()
        snapshot = {
            'service_lane_code': visit.service_lane.code if visit.service_lane else None,
            'urgency_hint': visit.urgency_hint,
        }
        related = {
            'related_classification': classification,
        } if classification else {}
        return snapshot, dict(snapshot), related

    @staticmethod
    def _priority_override_snapshots(visit):
        system = {'priority_score': visit.priority_score}
        staff_decision = {'priority_score': visit.priority_score + 20}
        return system, staff_decision, {}

    @staticmethod
    def _wait_time_override_snapshots(visit):
        estimate = WaitTimeEstimate.objects.filter(
            visit=visit).order_by('-created_at').first()
        system = {
            'queue_wait_minutes': estimate.queue_wait_minutes,
            'service_minutes': estimate.service_minutes,
            'total_minutes': estimate.total_minutes,
        } if estimate else {'total_minutes': 0}
        staff_decision = {
            'queue_wait_minutes': system.get('queue_wait_minutes', 0) + 15,
            'service_minutes': system.get('service_minutes', 8),
            'total_minutes': system.get('total_minutes', 0) + 15,
        }
        related = {'related_wait_estimate': estimate} if estimate else {}
        return system, staff_decision, related

    @staticmethod
    def _step_status_override_snapshots(visit):
        plan = VisitFlowPlan.objects.filter(visit=visit).first()
        step = plan.steps.get(step_type=DiagnosticStep.StepType.PAYMENT)
        system = {'step_id': step.pk, 'status': step.status}
        staff_decision = {'step_id': step.pk, 'status': 'SKIPPED'}
        return system, staff_decision, {'related_step': step}
