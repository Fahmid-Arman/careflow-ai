# UniCareFlow — Testing Guide

---

## Running Tests

### Run the full test suite

```bash
python manage.py test
```

### Run tests for a specific app

```bash
python manage.py test accounts
python manage.py test students
python manage.py test cases
python manage.py test appointments
python manage.py test accommodations
python manage.py test audit
python manage.py test dashboard
```

### Run with verbose output

```bash
python manage.py test --verbosity=2
```

### Run multiple apps together

```bash
python manage.py test accounts students cases appointments accommodations audit dashboard
```

---

## Current Test Status

**202 tests passing** across all 7 apps.

| App | Test Count | Test Classes |
|---|---|---|
| `accounts` | 21 | `UserModelTests`, `LoginViewTests`, `LogoutViewTests`, `RegisterViewTests` |
| `students` | 13 | `StudentProfileModelTests`, `ProfileEditViewTests`, `ProfileDetailViewTests` |
| `cases` | 40 | `SupportRequestModelTests`, `SubmitSupportRequestViewTests`, `AllSupportRequestsViewTests`, `AssignCaseViewTests`, `CaseAssignmentModelTests`, `AssignedCasesViewTests` |
| `appointments` | 30 | `AppointmentModelTests`, `ScheduleAppointmentViewTests`, `MyAppointmentsViewTests`, `AllAppointmentsViewTests`, `AppointmentDetailViewTests` |
| `accommodations` | 52 | `AccommodationRequestModelTests`, `SubmitAccommodationViewTests`, `MyAccommodationsViewTests`, `AccommodationDetailViewTests`, `AllAccommodationsViewTests`, `ApprovalRecordModelTests`, `ReviewAccommodationViewTests` |
| `audit` | 18 | `AuditLogModelTests`, `AuditLogViewTests`, `WorkflowAuditIntegrationTests` |
| `dashboard` | 28 | `StudentDashboardTests`, `OfficerDashboardTests`, `AdvisorDashboardTests`, `ReviewerDashboardTests`, `AdminDashboardTests` |
| **Total** | **202** | |

---

## What Is Tested

### Authentication (`accounts`)
- User model role properties (`is_student`, `is_advisor`, etc.)
- User `__str__` representation
- Default role is `STUDENT`
- Login with valid credentials
- Login with wrong credentials
- Redirect for authenticated users visiting login/register
- Logout redirects to login page

### Student Profiles (`students`)
- Profile can be created and linked to user
- `student_id` must be unique
- `year_of_study` boundary validation (1–6)
- Only students can access profile views
- Student without a profile is redirected to create form

### Support Requests and Case Assignment (`cases`)
- Only students can submit requests
- Pending requests can be assigned to advisors
- Already-assigned requests cannot be assigned again
- Only advisors can see their assigned cases
- Officer/admin can see all requests
- `CaseAssignment.clean()` validates advisor role and officer role

### Appointments (`appointments`)
- Appointment cannot be in the past
- Advisor cannot double-book same date/time
- Student cannot double-book same date/time
- Only the assigned advisor can schedule for their case
- Role-based access for detail view

### Accommodation Requests and Approvals (`accommodations`)
- Only students can submit accommodation requests
- Reviewer/admin can see all requests
- Already-reviewed requests cannot be reviewed again
- `ApprovalRecord.clean()` validates reviewer role and non-empty decision note
- Approving updates `AccommodationRequest.status` to `APPROVED`
- Student can see their own decision note on detail page

### Audit Logging (`audit`)
- `log_action()` creates `AuditLog` with correct actor, action, target
- Works with `target=None` and `actor=None`
- `metadata` defaults to `{}`
- Only admins can view audit log list and detail
- Integration: submitting a support request creates an audit log
- Integration: assigning a case creates an audit log
- Integration: approving an accommodation creates an audit log

### Dashboards (`dashboard`)
- Each role sees only their own data (isolation verified)
- Wrong-role users are redirected
- Stat counts are accurate (tested with known data)
- Recent activity lists are included in context
- Unauthenticated users are redirected to login

---

## Test Philosophy

- **Model tests** verify business logic in `clean()`, `__str__`, ordering, and field validation
- **View tests** verify access control (role guards), correct redirects, and template rendering
- **Integration tests** (in `audit`) verify that views call `log_action()` and records are created
- **Isolation tests** (in `dashboard`) verify that a user only sees their own data, not other users'
- Tests use `force_login()` to bypass password authentication, keeping tests fast and focused
- All tests use an in-memory SQLite database (Django test runner default)
