# UniCareFlow — Features Reference

A complete list of all implemented features, organized by module and user role.

---

## Feature List by Module

### `accounts` — Authentication and User Management
- [x] Custom `User` model with `role` field (`STUDENT`, `SUPPORT_OFFICER`, `ADVISOR`, `REVIEWER`, `ADMIN`)
- [x] `is_student`, `is_advisor`, `is_support_officer`, `is_reviewer`, `is_admin_role` helper properties
- [x] User registration with role selection
- [x] Login and logout views
- [x] Role-based post-login redirect (each role goes to its own dashboard)
- [x] `get_role_redirect()` helper in `accounts/views.py`

### `students` — Student Profile
- [x] `StudentProfile` model (one-to-one with User)
- [x] Fields: `student_id`, `date_of_birth`, `program`, `year_of_study`, `phone_number`, `emergency_contact`
- [x] Create/update profile form
- [x] Profile detail view (student only)

### `cases` — Support Requests and Case Assignment
- [x] `SupportRequest` model with type choices (ACADEMIC, PERSONAL, FINANCIAL, HEALTH, OTHER)
- [x] Status lifecycle: PENDING → IN_PROGRESS → RESOLVED → CLOSED
- [x] Student submit view
- [x] Student "my requests" list view
- [x] Detail view (student, officer, advisor per role rules)
- [x] All requests view (officer/admin only)
- [x] `CaseAssignment` model (one-to-one with SupportRequest)
- [x] Officer assign view with advisor dropdown
- [x] Advisor "assigned cases" list view

### `appointments` — Appointment Scheduling
- [x] `Appointment` model linked to `CaseAssignment`
- [x] Status choices: SCHEDULED, COMPLETED, CANCELLED
- [x] Advisor-only schedule view
- [x] Time-conflict validation (advisor and student cannot double-book)
- [x] Student "my appointments" view
- [x] Advisor "my appointments" view
- [x] All appointments view (officer/admin)
- [x] Appointment detail view with role-based access

### `accommodations` — Accommodation Requests and Approvals
- [x] `AccommodationRequest` model with type choices (DEADLINE_EXTENSION, EXAM_SUPPORT, ATTENDANCE_CONSIDERATION, ACCESSIBILITY_SUPPORT, OTHER)
- [x] Status lifecycle: SUBMITTED → UNDER_REVIEW → APPROVED / REJECTED
- [x] `can_be_reviewed()` helper method
- [x] Student submit view
- [x] Student "my requests" list view
- [x] Accommodation detail view (student own, reviewer/admin)
- [x] All accommodations view (reviewer/admin)
- [x] `ApprovalRecord` model (one-to-one with AccommodationRequest)
- [x] Reviewer/Admin review form (decision + decision note)
- [x] Review view with already-reviewed guard
- [x] Decision displayed on detail page

### `audit` — Audit Logging
- [x] `AuditLog` model (actor, action, target_model, target_id, description, metadata, created_at)
- [x] `log_action()` utility function
- [x] Auto-logging in: support request submit, case assign, appointment schedule, accommodation submit, accommodation approve/reject
- [x] Audit log list view (admin only)
- [x] Audit log detail view (admin only)
- [x] Read-only admin registration (no add/change via admin UI)

### `dashboard` — Role-Based Dashboards with Live Stats
- [x] Student dashboard — own request, appointment, and accommodation counts
- [x] Officer dashboard — pending/active/resolved counts + recent requests table
- [x] Advisor dashboard — assigned cases + appointment status counts + recent cases table
- [x] Reviewer dashboard — submitted/under-review/approved/rejected counts + recent accommodations table
- [x] Admin dashboard — 8 global stat cards + recent audit logs table
- [x] Wrong-role redirect with message

---

## Role-Wise Feature Access Summary

| Feature | Student | Officer | Advisor | Reviewer | Admin |
|---|:---:|:---:|:---:|:---:|:---:|
| Register / Login / Logout | ✅ | ✅ | ✅ | ✅ | ✅ |
| View own dashboard | ✅ | ✅ | ✅ | ✅ | ✅ |
| Manage own student profile | ✅ | — | — | — | — |
| Submit support request | ✅ | — | — | — | — |
| View own support requests | ✅ | — | — | — | — |
| View all support requests | — | ✅ | — | — | ✅ |
| Assign case to advisor | — | ✅ | — | — | ✅ |
| View assigned cases | — | — | ✅ | — | — |
| Schedule appointment | — | — | ✅ | — | — |
| View own appointments | ✅ | — | ✅ | — | — |
| View all appointments | — | ✅ | — | — | ✅ |
| Submit accommodation request | ✅ | — | — | — | — |
| View own accommodations | ✅ | — | — | — | — |
| View all accommodations | — | — | — | ✅ | ✅ |
| Review accommodation | — | — | — | ✅ | ✅ |
| View audit logs | — | — | — | — | ✅ |

---

## Future Feature Ideas

| Feature | Priority | Notes |
|---|---|---|
| Pagination on all list views | High | Large datasets will need it |
| Search/filter on list views | High | Officer/admin need quick search |
| Email notifications | Medium | Status change alerts to students |
| CSV/Excel export | Medium | Admin reporting |
| Session notes by advisors | Medium | Post-appointment notes |
| Password reset flow | Medium | Standard auth feature |
| PostgreSQL production config | High | Before deployment |
| Deployment (Render/Railway) | Medium | Portfolio live demo |
| Object-level permissions | Low | Fine-grained data isolation |
| UI improvements and mobile | Low | Better Bootstrap layout |
