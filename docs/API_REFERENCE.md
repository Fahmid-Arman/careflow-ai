# API Reference

Base path: `/api/v1/` · All endpoints require an authenticated session unless noted. Unsafe methods (POST) additionally require the `X-CSRFToken` header matching the `csrftoken` cookie.

## Conventions

- **Pagination** — DRF list endpoints (`departments`, `service-lanes`, `providers`, `patients`, `visits`, `diagnostic-steps`) return `{count, next, previous, results}` with a page size of 25. The queue and override-history endpoints return a compact `{count, results}`.
- **Errors** — validation failures return `400` with per-field arrays (or `non_field_errors`); permission failures return `403 {"detail": …}`; missing objects return `404`.
- **Roles** — "All staff" means any authenticated clinic role. The backend permission classes are authoritative; the UI additionally hides disallowed actions.

## Health and authentication

| Method | Endpoint | Roles | Notes |
|--------|----------|-------|-------|
| GET | `/health/` | public | `{"status": "ok", "service": "careflow-ai"}` |
| GET | `/auth/csrf/` | public | Sets the `csrftoken` cookie |
| POST | `/auth/login/` | public | `{username, password}` → user payload, sets session cookie |
| POST | `/auth/logout/` | authenticated | Clears the session |
| GET | `/auth/me/` | authenticated | Current user with `role` and `role_display` |

## Catalog

| Method | Endpoint | Roles | Notes |
|--------|----------|-------|-------|
| GET | `/departments/` | All staff | Departments with capacity and base service minutes |
| GET | `/service-lanes/` | All staff | Seven operational lanes with default departments |
| GET | `/providers/` | All staff | Providers with department and availability |

## Patients

| Method | Endpoint | Roles | Notes |
|--------|----------|-------|-------|
| GET | `/patients/?q=` | All staff | Search by name or patient code |
| POST | `/patients/` | Admin, Front Desk | `{full_name, age, sex?, phone?, risk_flag?, notes?}` |
| GET | `/patients/<id>/` | All staff | Detail including visit history |

## Visits and workflow actions

| Method | Endpoint | Roles | Notes |
|--------|----------|-------|-------|
| GET | `/visits/` | All staff | Filters: `status`, `department`, `service_lane` (id or code), `patient` |
| POST | `/visits/` | Admin, Front Desk | `{patient, visit_type, chief_complaint_text, urgency_hint?, risk_flag?, service_lane?, department?, assigned_provider?}` |
| GET | `/visits/<id>/` | All staff | Aggregate: classification, active queue entry, latest wait estimate, flow plan, overrides |
| POST | `/visits/<id>/classify/` | Admin, Front Desk, Triage Nurse | Runs service-lane classification; returns lane, confidence, explanation |
| POST | `/visits/<id>/recalculate-priority/` | Admin, Triage Nurse | Persists a fresh score; returns `{priority_score, tier, breakdown}` |
| POST | `/visits/<id>/wait-estimate/` | Admin, Front Desk, Triage Nurse, Diagnostics | Optional `{department?, queue_entry?, persist?}` |
| POST | `/visits/<id>/flow-plan/` | Admin, Triage Nurse, Diagnostics | Optional `{replace_existing}`; returns plan with ordered steps |
| POST | `/visits/<id>/mark-waiting/` | Admin, Front Desk, Triage Nurse | Moves to WAITING and creates the queue entry; returns `{visit, queue_entry}` |
| GET | `/visits/<id>/overrides/` | All staff | Override history, `{count, results}` |
| POST | `/visits/<id>/overrides/` | per override type | See role matrix; requires `{override_type, decision_type, system_recommendation, staff_decision, reason}` |

## Queue

| Method | Endpoint | Roles | Notes |
|--------|----------|-------|-------|
| GET | `/queue/` | All staff | Deterministic order (tier, then score); filters: `department`, `service_lane` (id or code), `state`. Returns `{count, results}` with per-item `priority_score`, `tier`, and `breakdown` |

## Diagnostic steps

| Method | Endpoint | Roles | Notes |
|--------|----------|-------|-------|
| GET | `/diagnostic-steps/` | All staff | Filters: `status`, `step_type`, `department` |
| POST | `/diagnostic-steps/<id>/advance/` | Admin, Doctor, Diagnostics | `{status}`; valid transitions: `PENDING → IN_PROGRESS/SKIPPED/CANCELLED`, `IN_PROGRESS → DONE/CANCELLED`. Doctors are limited to consultation/review step types on their own (or unassigned) visits; Diagnostics to operational step types |

## Dashboard

| Method | Endpoint | Roles | Notes |
|--------|----------|-------|-------|
| GET | `/dashboard/stats/` | Admin, Front Desk, Triage Nurse | Optional `?date=YYYY-MM-DD` (defaults to today). Returns `summary`, `by_service_lane`, `by_department`, `flow_steps`, `overrides`, `busiest` |
