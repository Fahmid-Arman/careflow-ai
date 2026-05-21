# UniCareFlow — Student Support and Accommodation Management System
## Project Planning Document

---

## 1. Project Summary

UniCareFlow is a web-based case management system for university students who need academic or personal support. Students can submit support requests and accommodation requests through the system. Support officers review and assign cases. Advisors or counselors manage appointments and write session notes. Reviewers approve or reject accommodation requests. Admins have full visibility over all activity, audit logs, and reports.

The goal is to replace scattered emails, office visits, and paper forms with a structured, secure, and trackable digital workflow.

---

## 2. Problem Statement

University students facing academic difficulties, personal challenges, or disability-related needs often have to:

- Send emails that go unanswered or get lost
- Visit multiple offices without knowing who handles what
- Fill out paper forms with no confirmation or tracking
- Wait without knowing the status of their request
- Repeat their story to multiple staff members

There is no central place where a student can submit a request, track its status, communicate with support staff, or know what happens next. Staff members also struggle because there is no system to assign cases, log progress, schedule appointments, or approve accommodations in an organized way.

UniCareFlow solves this by providing a structured digital workflow for every step of the student support process.

---

## 3. Why This Project Is Useful

| Role | Why They Need It |
|---|---|
| **Student** | Can submit requests, track status, view appointment details, and see accommodation decisions — all in one place |
| **Support Officer** | Can review incoming requests, assign them to the right advisor, and monitor case progress |
| **Advisor / Counselor** | Can manage their assigned cases, schedule appointments, and write session notes |
| **Reviewer** | Can review accommodation requests with full case history and approve or reject with documented reasoning |
| **Admin** | Can see all system activity, generate reports, view audit logs, and manage user roles |

---

## 4. Why This Project Aligns with Therap BD

Therap BD builds enterprise healthcare and human services software. UniCareFlow mirrors several core principles of that kind of software:

| Therap BD Principle | How UniCareFlow Reflects It |
|---|---|
| **Workflow management** | Clear multi-step workflows: submit → assign → schedule → note → approve |
| **Role-based access control** | Five distinct roles with different permissions enforced at the view level |
| **Relational database design** | Multiple related models with foreign keys, status fields, and constraints |
| **Case management** | Each support request becomes a trackable case with assignment, notes, and history |
| **Documentation** | Session notes, approval records, and case history are all stored and viewable |
| **Audit logs** | Every important action (create, update, approve, reject) is logged with user and timestamp |
| **Secure data handling** | Students cannot see each other's data; role-based access enforced throughout |

---

## 5. User Roles

| Role | Description |
|---|---|
| **Student** | A registered university student who can submit support and accommodation requests |
| **Support Officer** | A staff member who reviews incoming requests and assigns them to advisors |
| **Advisor / Counselor** | A staff member assigned to manage cases, schedule appointments, and write session notes |
| **Reviewer** | A senior staff member who reviews accommodation requests and makes approval decisions |
| **Admin** | A superuser who manages everything: users, roles, reports, audit logs |

---

## 6. Role Permissions

### Student
**Can do:**
- Register and log in
- Complete their own student profile
- Submit support requests
- Submit accommodation requests
- View their own case status and appointment details
- View decisions on their accommodation requests

**Cannot do:**
- View other students' cases or profiles
- Assign cases
- Write session notes
- Approve or reject accommodation requests
- Access audit logs or reports

---

### Support Officer
**Can do:**
- View all new and open support requests
- Assign cases to advisors
- Update case status (e.g., open, in-progress, closed)
- View case history

**Cannot do:**
- Write session notes
- Approve or reject accommodation requests
- View audit logs
- Edit student profiles

---

### Advisor / Counselor
**Can do:**
- View cases assigned to them
- Schedule appointments with students
- Write and update session notes for their assigned cases
- Mark cases as resolved

**Cannot do:**
- View cases not assigned to them
- Approve or reject accommodation requests
- Assign cases to other advisors
- Access admin reports

---

### Reviewer
**Can do:**
- View accommodation requests pending review
- Approve or reject accommodation requests with written reasoning
- View case history related to an accommodation request

**Cannot do:**
- Assign cases
- Write session notes
- View unrelated student records
- Access audit logs

---

### Admin
**Can do:**
- View and manage all users and roles
- View all cases, requests, notes, and decisions
- Access all audit logs
- Generate and view reports and dashboards
- Deactivate accounts

**Cannot do:**
- Nothing is restricted from Admin

---

## 7. Main Modules

| Module | Description |
|---|---|
| **Authentication & Access Control** | Login, logout, registration, role assignment, permission enforcement |
| **Student Profile** | Extended profile linked to User: student ID, department, year, contact info |
| **Support Request / Intake** | Student submits a request with type (academic, personal, financial) and description |
| **Case Assignment** | Support officer assigns a request to an advisor, creating a case record |
| **Appointment Scheduling** | Advisor schedules a meeting with the student; conflict prevention included |
| **Session Notes** | Advisor writes notes after an appointment; attached to the case |
| **Accommodation Request** | Student submits a request for academic accommodation (e.g., deadline extension) |
| **Approval Workflow** | Reviewer reviews accommodation request and approves/rejects with reasoning |
| **Audit Logs** | System records every significant action with actor, action, timestamp, object |
| **Reports / Dashboard** | Summary views per role: pending cases, open requests, recent activity |

---

## 8. Main Workflows

### Workflow 1: Student Submits a Support Request
1. Student logs in and navigates to "Submit Support Request"
2. Student fills in request type, subject, and description
3. Student submits the form
4. System creates a `SupportRequest` record with status `PENDING`
5. System logs the action in `AuditLog`
6. Student sees confirmation and can track status

---

### Workflow 2: Support Officer Reviews and Assigns Case
1. Support Officer logs in and sees the list of pending requests
2. Officer opens a request to view details
3. Officer selects an advisor from a dropdown and submits the assignment form
4. System creates a `CaseAssignment` record linking the request to the advisor
5. System updates request status to `IN_PROGRESS`
6. System logs the assignment action in `AuditLog`

---

### Workflow 3: Advisor Schedules an Appointment
1. Advisor logs in and views their assigned cases
2. Advisor opens a case and clicks "Schedule Appointment"
3. Advisor selects date, time, and location
4. System checks for time conflicts with existing appointments
5. If no conflict, system creates an `Appointment` record
6. System logs the scheduling action in `AuditLog`

---

### Workflow 4: Advisor Writes a Session Note
1. Advisor opens a case after an appointment
2. Advisor clicks "Add Session Note"
3. Advisor writes the note content and saves
4. System creates a `SessionNote` record linked to the case
5. System logs the note creation in `AuditLog`

---

### Workflow 5: Student Submits an Accommodation Request
1. Student logs in and navigates to "Request Accommodation"
2. Student fills in accommodation type, reason, supporting details
3. Student submits the form
4. System creates an `AccommodationRequest` with status `SUBMITTED`
5. System logs the submission in `AuditLog`

---

### Workflow 6: Reviewer Approves or Rejects an Accommodation Request
1. Reviewer logs in and sees pending accommodation requests
2. Reviewer opens a request and reviews the student's information and reason
3. Reviewer selects Approve or Reject, writes a decision note
4. Reviewer submits the decision
5. System creates an `ApprovalRecord` and updates `AccommodationRequest` status
6. System logs the decision in `AuditLog`

---

### Workflow 7: Admin Views Dashboard and Audit Logs
1. Admin logs in and sees the admin dashboard
2. Dashboard shows: total cases, open requests, pending accommodations, recent audit entries
3. Admin can navigate to the full audit log list and filter by date, user, or action type
4. Admin can view individual user profiles and manage roles

---

## 9. Database Model List

### User (extends Django's AbstractUser)
- **Purpose:** Core account for all system users
- **Important fields:** `username`, `email`, `password`, `role` (Student/Officer/Advisor/Reviewer/Admin), `is_active`
- **Relationships:** One-to-one with `StudentProfile`; one-to-many with `SupportRequest`, `AuditLog`

---

### StudentProfile
- **Purpose:** Stores university-specific information about a student
- **Important fields:** `student_id`, `department`, `year_of_study`, `phone_number`, `emergency_contact`
- **Relationships:** One-to-one with `User`

---

### SupportRequest
- **Purpose:** Represents a student's request for support
- **Important fields:** `student` (FK to User), `request_type` (academic/personal/financial), `subject`, `description`, `status` (PENDING/IN_PROGRESS/RESOLVED/CLOSED), `created_at`, `updated_at`
- **Relationships:** FK to `User` (student); one-to-one with `CaseAssignment`

---

### CaseAssignment
- **Purpose:** Records which advisor was assigned to a support request
- **Important fields:** `support_request` (FK), `assigned_to` (FK to User/advisor), `assigned_by` (FK to User/officer), `assigned_at`, `notes`
- **Relationships:** FK to `SupportRequest`, FK to `User` (twice)

---

### Appointment
- **Purpose:** Represents a scheduled meeting between student and advisor
- **Important fields:** `case_assignment` (FK), `student` (FK), `advisor` (FK), `scheduled_date`, `scheduled_time`, `location`, `status` (SCHEDULED/COMPLETED/CANCELLED)
- **Relationships:** FK to `CaseAssignment`, FK to `User` (student and advisor)

---

### SessionNote
- **Purpose:** A note written by an advisor after a session
- **Important fields:** `appointment` (FK), `written_by` (FK to User), `content`, `created_at`, `is_confidential`
- **Relationships:** FK to `Appointment`, FK to `User`

---

### AccommodationRequest
- **Purpose:** A student's request for academic accommodation
- **Important fields:** `student` (FK), `accommodation_type`, `reason`, `supporting_info`, `status` (SUBMITTED/UNDER_REVIEW/APPROVED/REJECTED), `submitted_at`
- **Relationships:** FK to `User`; one-to-one with `ApprovalRecord`

---

### ApprovalRecord
- **Purpose:** Stores the reviewer's decision on an accommodation request
- **Important fields:** `accommodation_request` (FK), `reviewed_by` (FK to User), `decision` (APPROVED/REJECTED), `decision_note`, `decided_at`
- **Relationships:** FK to `AccommodationRequest`, FK to `User`

---

### AuditLog
- **Purpose:** Records every significant system action for accountability
- **Important fields:** `actor` (FK to User), `action` (e.g., "SUBMITTED_REQUEST", "APPROVED_ACCOMMODATION"), `target_model`, `target_id`, `timestamp`, `extra_data` (JSON or text)
- **Relationships:** FK to `User`

---

### Notification *(optional, low priority)*
- **Purpose:** In-app notifications for key events
- **Important fields:** `recipient` (FK to User), `message`, `is_read`, `created_at`
- **Relationships:** FK to `User`

---

## 10. Important Business Rules

1. **Data isolation:** A student can only view their own support requests, accommodation requests, and appointments — never another student's.
2. **Advisor scope:** An advisor can only view cases that are assigned to them.
3. **Reviewer scope:** A reviewer can only see accommodation requests pending review and the associated case context.
4. **Admin sees all:** Admin has unrestricted read and write access across all records.
5. **Closed case protection:** A case with status `CLOSED` cannot be edited without Admin action.
6. **Audit on every action:** Any create, update, status change, approval, or rejection must generate an `AuditLog` entry automatically.
7. **Appointment conflict prevention:** Two appointments cannot be scheduled for the same advisor at the same date and time.
8. **Accommodation status transitions:** Valid transitions only: `SUBMITTED → UNDER_REVIEW → APPROVED` or `SUBMITTED → UNDER_REVIEW → REJECTED`. No skipping steps.
9. **Role enforcement in views:** Permissions are checked at the Django view level (not just the template level).
10. **One profile per student:** A student can only have one `StudentProfile`. It is created on first login or registration.

---

## 11. Minimum Viable Product Scope for 3 Months

### Must Build First (Core MVP)
- [ ] User registration, login, logout
- [ ] Role assignment (Student, Officer, Advisor, Reviewer, Admin)
- [ ] Student profile creation
- [ ] Submit and view support requests (Student)
- [ ] Review and assign cases (Support Officer)
- [ ] View assigned cases and schedule appointments (Advisor)
- [ ] Write session notes (Advisor)
- [ ] Submit accommodation requests (Student)
- [ ] Approve / reject accommodation requests (Reviewer)
- [ ] Basic audit log recording
- [ ] Admin dashboard with summary counts

### Can Be Added Later
- [ ] Notifications (in-app)
- [ ] Advanced filtering and search
- [ ] Report export (CSV or PDF)
- [ ] Email notifications
- [ ] Pagination for large lists
- [ ] Case reopen workflow
- [ ] Bulk assignment by officer

---

## 12. Features to Avoid for Now

These features are outside the scope of this portfolio project and should not be built:

| Feature | Why to Avoid |
|---|---|
| Real-time chat | Requires WebSockets (Django Channels) — too complex for now |
| Payment system | Not relevant to the problem domain |
| AI recommendations | Not aligned with backend portfolio goals |
| Mobile app | Separate technology stack; out of scope |
| Microservices | Single Django project is the right starting point |
| Complex notification system | Simple in-app messages are enough if notifications are added |
| External file uploads for accommodations | Can use plain text fields initially |
| Email integration | Can be added in a later phase |

---

## 13. Suggested Django App Structure

```
unicareflow/              ← Django project root (settings, urls, wsgi)
├── accounts/             ← User model, login, logout, registration, role logic
├── students/             ← StudentProfile model and profile views
├── cases/                ← SupportRequest, CaseAssignment models and views
├── appointments/         ← Appointment and SessionNote models and views
├── accommodations/       ← AccommodationRequest and ApprovalRecord models and views
├── audit/                ← AuditLog model and utility functions
├── dashboard/            ← Role-specific dashboards and summary views
├── templates/            ← All HTML templates
├── static/               ← CSS, JS, images
└── docs/                 ← Project documentation
```

**Why this structure?**
- Each app handles one domain of the system
- Easier to develop, test, and debug one module at a time
- Follows Django's "one app per concern" convention
- Keeps models, views, and URLs organized by feature

---

## 14. First 10 Git Commits

| # | Commit Message | What It Covers |
|---|---|---|
| 1 | `docs: add initial project plan` | Add `docs/PROJECT_PLAN.md` |
| 2 | `chore: initialize Django project and app structure` | Create Django project, all apps, requirements.txt, .gitignore |
| 3 | `feat(accounts): create custom User model with role field` | Custom AbstractUser with role choices, initial migration |
| 4 | `feat(accounts): implement login, logout, and registration views` | Auth views, forms, and templates |
| 5 | `feat(students): create StudentProfile model and profile form` | StudentProfile model, form, create/update view |
| 6 | `feat(cases): create SupportRequest model and student submit view` | SupportRequest model, form, and student-facing submit page |
| 7 | `feat(cases): add CaseAssignment model and officer assign view` | CaseAssignment model and support officer case assignment view |
| 8 | `feat(appointments): create Appointment and SessionNote models and views` | Appointment scheduling, session note form, advisor views |
| 9 | `feat(accommodations): create AccommodationRequest and ApprovalRecord models` | Student submit accommodation, reviewer approve/reject views |
| 10 | `feat(audit): implement AuditLog model and logging utility` | AuditLog model, helper function to log actions, wire into existing views |

---

## 15. What I Must Understand Before Coding

### Django Project vs App
A **Django project** is the entire application (settings, database config, URL router). A **Django app** is a self-contained module inside the project that handles one part of the system (e.g., `cases`, `appointments`). One project can have many apps.

### Model
A `Model` is a Python class that maps to a database table. Each attribute of the class becomes a column. Django's ORM handles all SQL automatically. Example: `SupportRequest` model = `cases_supportrequest` table.

### View
A `View` is a Python function or class that receives a web request and returns a response (usually an HTML page). Views contain your business logic — checking permissions, querying the database, passing data to templates.

### Template
A `Template` is an HTML file with special Django syntax (`{{ variable }}`, `{% if %}`, `{% for %}`) that lets you display dynamic data from views. Django renders the template and sends the final HTML to the browser.

### URL Routing
`urls.py` files map URL paths to view functions. Example: the path `/cases/submit/` maps to the `submit_request` view function. Each app has its own `urls.py`, and the project's main `urls.py` includes them all.

### Form
A Django `Form` or `ModelForm` handles HTML forms. It validates user input, shows error messages, and makes it easy to save data to the database. You should always use forms instead of reading `request.POST` manually.

### ORM (Object-Relational Mapper)
The ORM lets you query the database using Python instead of SQL. Example: `SupportRequest.objects.filter(student=request.user, status='PENDING')` generates the correct SQL automatically.

### Migration
Every time you change a model, you run `makemigrations` to create a migration file and `migrate` to apply it to the database. Migrations track your database schema changes like version control.

### Authentication
Django has a built-in authentication system. You extend it by creating a custom `User` model. Use `@login_required` to protect views and `request.user` to get the currently logged-in user.

### Permission
Django supports group-based and object-level permissions. For this project, you will check `request.user.role` in views and use decorators or mixins to enforce access rules (e.g., only Advisors can write session notes).

### Foreign Key
A `ForeignKey` field links one model to another. Example: `SupportRequest.student = ForeignKey(User)` means each support request belongs to one user. Django handles the JOIN queries automatically.

### Audit Log
An audit log is a record of "who did what and when." You will create a helper function like `log_action(actor, action, target)` and call it inside views whenever an important action happens (submit, assign, approve, reject).

---

## Next Steps

1. Read through this document fully and make sure you understand every section.
2. Set up your local development environment: Python, pip, virtualenv, PostgreSQL.
3. Review Git basics if needed (commit, push, branch).
4. When ready, start Commit #2: initialize the Django project and app structure.
5. Do not skip the `accounts` app — the custom User model must be defined before any other model.

---

*Document created: 2026-05-21*
*Project: UniCareFlow — Student Support and Accommodation Management System*
*Target: Therap BD — Software Engineer / Associate Software Engineer*
