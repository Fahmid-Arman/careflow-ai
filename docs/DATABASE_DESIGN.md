# UniCareFlow — Database Design

This document describes the relational data model for UniCareFlow.

---

## Design Philosophy

The database is designed following standard relational database principles:

- **Normalisation** — each table stores one type of entity, reducing data duplication
- **Foreign keys** — relationships between entities are enforced at the database level
- **OneToOne relationships** — used where exactly one extension record can exist per parent (e.g. one profile per user, one decision per request)
- **Django ORM** — all schema is defined in Python model classes with `clean()` methods for business-logic validation

---

## Models

### `accounts.User`
Custom extension of Django's `AbstractUser`.

| Field | Type | Description |
|---|---|---|
| `username` | CharField | Login username |
| `email` | EmailField | User email |
| `first_name` | CharField | First name |
| `last_name` | CharField | Last name |
| `role` | CharField (choices) | STUDENT, SUPPORT_OFFICER, ADVISOR, REVIEWER, ADMIN |
| `password` | (Django default) | Hashed password |

---

### `students.StudentProfile`
One-to-one extension of `User` with academic details.

| Field | Type | Description |
|---|---|---|
| `user` | OneToOneField → User | The student this profile belongs to |
| `student_id` | CharField (unique) | University student ID |
| `date_of_birth` | DateField | Date of birth |
| `program` | CharField | Degree program name |
| `year_of_study` | PositiveIntegerField (1–6) | Current year |
| `phone_number` | CharField | Contact number |
| `emergency_contact` | CharField | Emergency contact name/number |

---

### `cases.SupportRequest`
A support request submitted by a student.

| Field | Type | Description |
|---|---|---|
| `student` | ForeignKey → User | The student who submitted it |
| `request_type` | CharField (choices) | ACADEMIC, PERSONAL, FINANCIAL, HEALTH, OTHER |
| `subject` | CharField | Short title |
| `description` | TextField | Full description |
| `status` | CharField (choices) | PENDING, IN_PROGRESS, RESOLVED, CLOSED |
| `created_at` | DateTimeField | Auto timestamp |
| `updated_at` | DateTimeField | Auto updated timestamp |

---

### `cases.CaseAssignment`
Assigns a support request to an advisor. One-to-one with SupportRequest.

| Field | Type | Description |
|---|---|---|
| `support_request` | OneToOneField → SupportRequest | The request being assigned |
| `assigned_to` | ForeignKey → User (Advisor) | The advisor who receives the case |
| `assigned_by` | ForeignKey → User (Officer) | The officer who made the assignment |
| `notes` | TextField (optional) | Assignment notes |
| `assigned_at` | DateTimeField | Auto timestamp |

---

### `appointments.Appointment`
An appointment scheduled by an advisor for a student.

| Field | Type | Description |
|---|---|---|
| `case_assignment` | ForeignKey → CaseAssignment | The case this appointment is for |
| `student` | ForeignKey → User (Student) | The student attending |
| `advisor` | ForeignKey → User (Advisor) | The advisor conducting it |
| `scheduled_date` | DateField | Date of appointment |
| `scheduled_time` | TimeField | Start time |
| `location` | CharField | Room or meeting link |
| `status` | CharField (choices) | SCHEDULED, COMPLETED, CANCELLED |
| `notes` | TextField (optional) | Advisor notes |

*Business rule: no two appointments can share the same advisor + date + time (or student + date + time) with status SCHEDULED.*

---

### `accommodations.AccommodationRequest`
A student's request for an academic accommodation.

| Field | Type | Description |
|---|---|---|
| `student` | ForeignKey → User | The student requesting |
| `accommodation_type` | CharField (choices) | DEADLINE_EXTENSION, EXAM_SUPPORT, ATTENDANCE_CONSIDERATION, ACCESSIBILITY_SUPPORT, OTHER |
| `reason` | CharField | Short reason |
| `supporting_info` | TextField | Full details / evidence |
| `status` | CharField (choices) | SUBMITTED, UNDER_REVIEW, APPROVED, REJECTED |
| `submitted_at` | DateTimeField | Auto timestamp |

---

### `accommodations.ApprovalRecord`
Stores a reviewer's decision on an accommodation request. One-to-one with AccommodationRequest.

| Field | Type | Description |
|---|---|---|
| `accommodation_request` | OneToOneField → AccommodationRequest | The request being decided |
| `reviewed_by` | ForeignKey → User (Reviewer/Admin) | The reviewer who decided |
| `decision` | CharField (choices) | APPROVED or REJECTED |
| `decision_note` | TextField | Written explanation (required) |
| `decided_at` | DateTimeField | Auto timestamp |

*Business rule: once an ApprovalRecord exists, the accommodation request cannot be reviewed again.*

---

### `audit.AuditLog`
Immutable record of key system actions.

| Field | Type | Description |
|---|---|---|
| `actor` | ForeignKey → User (nullable) | Who performed the action |
| `action` | CharField | Action identifier (e.g. `CASE_ASSIGNED`) |
| `target_model` | CharField | Class name of the affected object |
| `target_id` | PositiveIntegerField (nullable) | PK of the affected object |
| `description` | TextField | Human-readable description |
| `metadata` | JSONField | Optional extra context |
| `created_at` | DateTimeField | Auto timestamp |

*AuditLog entries are never edited or deleted through the application. Admin read-only.*

---

## Relationships Summary

```
User ────────────────── StudentProfile       (OneToOne)
User ────────────────── SupportRequest[]     (OneToMany — student FK)
SupportRequest ───────── CaseAssignment      (OneToOne)
CaseAssignment ──────── Appointment[]        (OneToMany)
User ────────────────── AccommodationRequest[] (OneToMany — student FK)
AccommodationRequest ── ApprovalRecord       (OneToOne)
User ────────────────── AuditLog[]           (OneToMany — actor FK, nullable)
```

---

## Entity Relationship Diagram

```mermaid
erDiagram
    USER {
        int id
        string username
        string email
        string role
    }

    STUDENT_PROFILE {
        int id
        string student_id
        string program
        int year_of_study
    }

    SUPPORT_REQUEST {
        int id
        string request_type
        string subject
        string status
    }

    CASE_ASSIGNMENT {
        int id
        string notes
        datetime assigned_at
    }

    APPOINTMENT {
        int id
        date scheduled_date
        time scheduled_time
        string status
        string location
    }

    ACCOMMODATION_REQUEST {
        int id
        string accommodation_type
        string reason
        string status
    }

    APPROVAL_RECORD {
        int id
        string decision
        text decision_note
        datetime decided_at
    }

    AUDIT_LOG {
        int id
        string action
        string target_model
        int target_id
        text description
        json metadata
        datetime created_at
    }

    USER ||--o| STUDENT_PROFILE : "has one"
    USER ||--o{ SUPPORT_REQUEST : "submits"
    SUPPORT_REQUEST ||--o| CASE_ASSIGNMENT : "assigned via"
    CASE_ASSIGNMENT ||--o{ APPOINTMENT : "has many"
    USER ||--o{ ACCOMMODATION_REQUEST : "submits"
    ACCOMMODATION_REQUEST ||--o| APPROVAL_RECORD : "decided by"
    USER ||--o{ AUDIT_LOG : "actor in"
    USER ||--o{ CASE_ASSIGNMENT : "assigned to (advisor)"
    USER ||--o{ CASE_ASSIGNMENT : "assigned by (officer)"
    USER ||--o{ APPOINTMENT : "advisor"
    USER ||--o{ APPOINTMENT : "student"
    USER ||--o{ APPROVAL_RECORD : "reviewed by"
```

---

## Why Relational?

- **Referential integrity** — Django's ForeignKey and OneToOneField enforce that related records exist
- **Prevents duplication** — student data is stored once in `User`/`StudentProfile`, referenced everywhere else
- **Auditability** — every `AuditLog` row references the `User` who acted, preserving history even if the user is anonymised
- **Query efficiency** — Django ORM's `select_related()` and `prefetch_related()` allow efficient joins across tables
