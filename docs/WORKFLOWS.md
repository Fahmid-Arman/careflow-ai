# UniCareFlow — Workflow Descriptions

Step-by-step descriptions of each major workflow in the UniCareFlow system.

---

## Workflow 1 — Student Support Request

**Who is involved:** Student → Support Officer → Advisor

### Steps

1. **Student registers and logs in**
   - Visits `/accounts/register/`, creates an account with role `STUDENT`
   - Logs in and is redirected to the Student Dashboard

2. **Student submits a support request**
   - Clicks "Submit Support Request" on the dashboard
   - Fills in: type (e.g. ACADEMIC), subject, and a detailed description
   - Submits the form — a `SupportRequest` is created with status `PENDING`
   - An `AuditLog` entry is created: `SUPPORT_REQUEST_SUBMITTED`

3. **Support Officer reviews pending requests**
   - Logs in, goes to Officer Dashboard
   - Sees "Pending Requests" count on the stat card
   - Clicks "View All Support Requests" to see the full list

4. **Support Officer assigns the case**
   - Clicks "Assign" on a PENDING request
   - Selects an Advisor from the dropdown and optionally adds notes
   - Submits — a `CaseAssignment` is created, `SupportRequest.status` changes to `IN_PROGRESS`
   - An `AuditLog` entry is created: `CASE_ASSIGNED`

5. **Advisor sees the assigned case**
   - Logs in, goes to Advisor Dashboard
   - "Assigned Cases" count increases
   - Clicks "My Assigned Cases" to see the list
   - Clicks into the case to view the student's request details

6. **Advisor schedules an appointment**
   - From the assigned case page, clicks "Schedule Appointment"
   - Fills in: date, time, location
   - System validates: date not in the past, no time conflict for advisor or student
   - Submits — an `Appointment` is created with status `SCHEDULED`
   - An `AuditLog` entry is created: `APPOINTMENT_SCHEDULED`

7. **Student views appointment**
   - Goes to Student Dashboard → "My Appointments"
   - Sees the upcoming appointment with date, time, and location

---

## Workflow 2 — Accommodation Request and Approval

**Who is involved:** Student → Reviewer (or Admin)

### Steps

1. **Student submits an accommodation request**
   - Clicks "Submit Accommodation Request" on the Student Dashboard
   - Fills in: accommodation type (e.g. EXAM_SUPPORT), a brief reason, and supporting information
   - Submits — an `AccommodationRequest` is created with status `SUBMITTED`
   - An `AuditLog` entry is created: `ACCOMMODATION_REQUEST_SUBMITTED`

2. **Reviewer sees pending accommodation requests**
   - Logs in, goes to Reviewer Dashboard
   - "Pending Reviews" count shows the number of submitted requests
   - Clicks "Review Accommodation Requests" to see the list

3. **Reviewer opens a request to review**
   - Clicks "Review" on a `SUBMITTED` or `UNDER_REVIEW` request
   - Sees the student's request summary: student name, accommodation type, reason, supporting information, current status

4. **Reviewer makes a decision**
   - Selects APPROVED or REJECTED from the decision dropdown
   - Writes a clear decision note explaining the reasoning
   - Submits — an `ApprovalRecord` is created
   - `AccommodationRequest.status` changes to `APPROVED` or `REJECTED`
   - An `AuditLog` entry is created: `ACCOMMODATION_REQUEST_APPROVED` or `ACCOMMODATION_REQUEST_REJECTED`

5. **Student views the decision**
   - Goes to "My Accommodation Requests" on the Student Dashboard
   - Clicks the request to view the detail page
   - Sees the Reviewer Decision section: decision (Approved/Rejected), reviewer name, decision note, and date

6. **Guard: already reviewed**
   - If a Reviewer tries to review an already-decided request, they are redirected with a warning message: "This accommodation request has already been reviewed."

---

## Workflow 3 — Audit Log Review (Admin)

**Who is involved:** Admin

### Steps

1. **Admin logs in and goes to Admin Dashboard**
   - Sees the "Audit Log Entries" stat card with the total count
   - Sees the "Recent Audit Logs" table showing the last 5 actions

2. **Admin views the full audit log list**
   - Clicks "View Audit Logs" button
   - Sees a paginated table: actor, action, target model, target ID, timestamp

3. **Admin views a specific log entry**
   - Clicks "View" on any row
   - Sees full detail: actor, action, target, description, metadata (if any), exact timestamp

4. **What is recorded automatically**
   - `SUPPORT_REQUEST_SUBMITTED` — when a student submits a request
   - `CASE_ASSIGNED` — when an officer assigns a case
   - `APPOINTMENT_SCHEDULED` — when an advisor schedules an appointment
   - `ACCOMMODATION_REQUEST_SUBMITTED` — when a student submits an accommodation request
   - `ACCOMMODATION_REQUEST_APPROVED` — when a reviewer approves
   - `ACCOMMODATION_REQUEST_REJECTED` — when a reviewer rejects

---

## Workflow 4 — Student Profile Management

**Who is involved:** Student

### Steps

1. **Student sees profile completion warning**
   - On the Student Dashboard, if no `StudentProfile` exists, a yellow alert says: "Your profile is incomplete. Complete your profile."

2. **Student creates or updates their profile**
   - Clicks the alert link or "Edit Profile" button
   - Fills in: student ID, date of birth, program, year of study, phone number, emergency contact
   - Submits — profile is saved and student is redirected to their profile detail page

3. **Student views their profile**
   - Clicks "View My Profile" on the dashboard
   - If no profile exists, they are redirected to the edit/create form

---

## Status Transitions Reference

### SupportRequest
```
PENDING → IN_PROGRESS (when CaseAssignment is created)
IN_PROGRESS → RESOLVED (manual, future feature)
RESOLVED → CLOSED (manual, future feature)
```

### AccommodationRequest
```
SUBMITTED → APPROVED (when ApprovalRecord.decision = APPROVED)
SUBMITTED → REJECTED (when ApprovalRecord.decision = REJECTED)
SUBMITTED → UNDER_REVIEW (future: set when reviewer opens review page)
```

### Appointment
```
SCHEDULED → COMPLETED (future: mark complete after meeting)
SCHEDULED → CANCELLED (future: cancel before meeting)
```
