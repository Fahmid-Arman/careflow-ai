# Role Permissions

CareFlow AI has five staff roles. Backend enum values stay stable; the UI presents short labels.

| Backend role | UI label | Description |
|--------------|----------|-------------|
| `ADMIN` | Admin | Clinic operations administrator; unrestricted access |
| `FRONT_DESK` | Front Desk | Registers patients and visits, runs intake, queues visits |
| `TRIAGE_NURSE` | Triage Nurse | Classifies visits, manages priority, plans flows |
| `PROVIDER` | Doctor | Consults patients; advances consultation/review steps |
| `DIAGNOSTIC_STAFF` | Diagnostics | Runs diagnostic/operational steps, estimates waits |

Enforcement is layered: the frontend hides pages and actions a role cannot use (`frontend/src/auth/roleAccess.ts`), while the DRF permission classes (`visits/permissions.py`, `patients/permissions.py`, `dashboard/permissions.py`) remain **authoritative** — any request that bypasses the UI still receives `403`.

## Page access

| Page | Admin | Front Desk | Triage Nurse | Doctor | Diagnostics |
|------|:-----:|:----------:|:------------:|:------:|:-----------:|
| Dashboard | ✓ | ✓ | ✓ | — | — |
| Queue | ✓ | ✓ | ✓ | ✓ | ✓ |
| Intake | ✓ | ✓ | — | — | — |
| Visits / Visit detail | ✓ | ✓ | ✓ | ✓ | ✓ |
| Flow Board | ✓ | — | ✓ (view only) | ✓ | ✓ |

Signed-in default route: Dashboard for dashboard-capable roles, otherwise Queue. Direct navigation to a blocked page renders an "Access restricted" state.

## Workflow actions

| Action | Admin | Front Desk | Triage Nurse | Doctor | Diagnostics |
|--------|:-----:|:----------:|:------------:|:------:|:-----------:|
| Register patient | ✓ | ✓ | — | — | — |
| Create visit | ✓ | ✓ | — | — | — |
| Classify visit | ✓ | ✓ | ✓ | — | — |
| Mark visit waiting | ✓ | ✓ | ✓ | — | — |
| Recalculate priority | ✓ | — | ✓ | — | — |
| Wait-time estimate | ✓ | ✓ | ✓ | — | ✓ |
| Generate flow plan | ✓ | — | ✓ | — | ✓ |
| Advance flow steps | ✓ (any) | — | — | ✓ (own step types) | ✓ (own step types) |
| View override history | ✓ | ✓ | ✓ | ✓ | ✓ |

## Step advancement by step type

| Step types | Advanceable by |
|------------|----------------|
| Doctor Review, Doctor Consultation, Urgent Review, Emergency Desk | Admin, Doctor |
| Registration, Payment, Sample Collection, Imaging, Report Collection, Pharmacy, Admin/Billing | Admin, Diagnostics |

Doctors additionally may only advance steps on visits that are unassigned or assigned to them; the backend enforces this ownership check at the object level.

## Override creation by type

| Override type | Allowed roles |
|---------------|---------------|
| Lane classification | Admin, Triage Nurse |
| Priority score | Admin, Triage Nurse |
| Wait-time estimate | Admin, Front Desk, Triage Nurse, Diagnostics |
| Flow plan | Admin, Triage Nurse, Doctor, Diagnostics |
| Step status | Admin, Doctor, Diagnostics |
| Routing | Admin, Triage Nurse |

Every override requires a written reason and records both the system recommendation and the staff decision for the audit trail.
