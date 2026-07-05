# Architecture

CareFlow AI is a two-tier application: a React single-page app talking to a Django REST Framework API backed by PostgreSQL. All business rules live in an explicit service layer; API views handle validation and permissions only, and every consequential workflow action writes an audit entry.

```mermaid
flowchart LR
    subgraph Client
        SPA["React SPA<br/>TypeScript · React Router<br/>TanStack Query · Axios"]
    end
    subgraph Dev server
        Proxy["Vite proxy<br/>/api → Django"]
    end
    subgraph Backend
        API["DRF API views<br/>session auth · CSRF<br/>role permission classes"]
        Services["Service layer<br/>VisitService · ClassificationService<br/>PriorityQueueService · WaitTimeService<br/>DiagnosticFlowService · OverrideService"]
        Audit["audit.log_action()"]
    end
    DB[("PostgreSQL")]

    SPA --> Proxy --> API --> Services --> DB
    Services --> Audit --> DB
```

## Backend apps

| App | Responsibility |
|-----|----------------|
| `accounts` | Custom `User` model with a clinic `Role` enum (`ADMIN`, `FRONT_DESK`, `TRIAGE_NURSE`, `PROVIDER`, `DIAGNOSTIC_STAFF`) |
| `api` | URL routing under `/api/v1/`, session auth endpoints (csrf/login/logout/me), health check |
| `catalog` | Reference data: `Department`, `ServiceLane`, `Provider` |
| `patients` | Synthetic `Patient` records with search and registration |
| `visits` | The workflow core: `PatientVisit`, `QueueEntry`, `ClassificationResult`, `WaitTimeEstimate`, `VisitFlowPlan`, `DiagnosticStep`, `StaffOverride`, plus all services and permission classes |
| `dashboard` | Operational stats aggregation and the idempotent synthetic-data seed command |
| `audit` | `AuditLog` model and the `log_action()` utility used by every service |
| `config` | Settings and the PostgreSQL-only database configuration |

## Service layer

API views never mutate models directly. Each workflow action delegates to a service that validates state transitions, performs the change atomically, and records an audit entry:

- **VisitService** — visit creation, queue-entry creation, mark-waiting transitions
- **ClassificationService** — rule-based service-lane classification with confidence and explanation
- **PriorityQueueService** — deterministic scoring (`tier` 0 for the emergency lane or critical urgency, then lane base priority + waiting time / 2 + risk + appointment components − department-load penalty) and ordered queue reads; scores are recomputed in memory on every queue read and persisted only by explicit recalculation
- **WaitTimeService** — capacity-aware estimates: queue wait derived from service minutes ahead divided by department parallel capacity
- **DiagnosticFlowService** — flow-plan generation from lane templates and step advancement with a strict transition map (`PENDING → IN_PROGRESS/SKIPPED/CANCELLED`, `IN_PROGRESS → DONE/CANCELLED`)
- **OverrideService** — accept/override decision recording with mandatory reason; structured decision payloads are validated per override type before they can be applied

## Frontend structure

```
frontend/src/
├── api/          # Axios client, typed API modules, response types
├── auth/         # AuthProvider (csrf → me bootstrap), route guards,
│                 # role access map, role presentation labels
├── components/
│   ├── layout/   # App shell, sidebar, topbar, access-restricted state
│   └── ui/       # Design-system primitives (Card, Badge, Button, …)
├── features/     # Feature components by domain
│   ├── dashboard/  ├── queue/  ├── intake/  ├── visits/  └── flow/
├── pages/        # Route-level pages
└── lib/          # Query client, formatters
```

Server state is owned by TanStack Query: query keys include filters (`['queue', filters]`, `['visit', id]`), mutations invalidate precisely the affected keys, and list screens use `keepPreviousData` with polling on the queue and flow board.

## Authentication and CSRF

Session-cookie authentication, no tokens in JavaScript-readable storage:

1. On boot the SPA calls `GET /api/v1/auth/csrf/` (sets the `csrftoken` cookie) and `GET /api/v1/auth/me/` to restore an existing session.
2. `POST /api/v1/auth/login/` verifies credentials and sets the `HttpOnly` session cookie.
3. Axios sends the CSRF token on unsafe methods via the `X-CSRFToken` header (`xsrfCookieName: 'csrftoken'`).
4. The Vite proxy forwards `/api` requests **without** rewriting the Host header (`changeOrigin: false`), so Django's CSRF origin check sees same-origin requests in both local and Docker setups.

Role enforcement is layered: the UI hides actions a role cannot perform (shared `roleAccess` map), while DRF permission classes remain authoritative and return 403 for anything that slips through.

## Data model overview

| Model | Purpose |
|-------|---------|
| `Patient` | Synthetic patient with demographics and risk flag |
| `PatientVisit` | One OPD visit: complaint, urgency hint, status lifecycle (`REGISTERED → WAITING → CALLED/IN_SERVICE/IN_DIAGNOSTIC → COMPLETED/CANCELLED`) |
| `QueueEntry` | A visit's place in a department queue with its own state machine; one active entry per visit enforced by a DB constraint |
| `ClassificationResult` | Predicted service lane + urgency with confidence and explanation snapshot |
| `WaitTimeEstimate` | Queue-wait / service / total minutes with method and inputs |
| `VisitFlowPlan` / `DiagnosticStep` | Ordered operational steps per visit with typed steps and status timestamps |
| `StaffOverride` | Accept/override decision with system recommendation, staff decision, reason, and applied state |
| `AuditLog` | Actor, action, target, and metadata for every service-level action |

## Why PostgreSQL

The workflow relies on database behavior that deserves a production-grade engine: conditional unique constraints (one active queue entry per visit), transactional multi-row updates in every service (visit + queue + audit in one atomic block), and JSON fields for classification explanations and override snapshots. The configuration is PostgreSQL-only by design — missing connection variables fail fast with an explicit error instead of silently degrading to a different engine.
