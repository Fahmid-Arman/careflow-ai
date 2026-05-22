# UniCareFlow — Interview Preparation Notes

Personal notes for explaining this project clearly and confidently in technical interviews.

---

## 60-Second Project Explanation

> *"UniCareFlow is a Django web application I built to simulate a university student support management system. Students can submit support and accommodation requests. Support officers assign incoming cases to advisors. Advisors schedule appointments. Reviewers approve or reject accommodation requests with a written decision note. Every significant action is recorded in an immutable audit log. There are five distinct user roles, each with their own dashboard showing real-time statistics. The project has 202 passing tests across all seven apps."*

---

## Why I Built This Project

I built UniCareFlow because:

1. **Personal relevance** — As a student, I have experienced how fragmented and unclear university support processes can be. This project solves a real problem I understand.

2. **Technical depth** — I wanted a project that covers the full stack of enterprise software concepts: a relational data model, role-based access control, workflow state machines, validation, audit logging, and testing — not just a CRUD app.

3. **Company alignment** — Therap BD and similar companies build care workflow and case management systems. UniCareFlow directly mirrors that domain: roles, case assignment, status tracking, audit trails, and structured decision workflows.

---

## Why Django?

- Django's **ORM** makes relational data modelling clean and readable in Python
- Django's **authentication system** provides a solid foundation that I extended with a custom User model
- Django's **TestCase** framework makes it easy to write tests without extra setup
- Django enforces **MVC/MVT architecture** by default, which keeps code organised
- It is the most common Python web framework in enterprise backend roles

---

## Why a Relational Database?

This problem is inherently relational:
- One user can have many support requests
- One support request has exactly one case assignment
- One case assignment can have many appointments
- One accommodation request has exactly one approval decision

Using a relational database (SQLite/PostgreSQL) with Django's ORM and ForeignKey/OneToOneField ensures:
- **Referential integrity** — orphaned records are not possible
- **Data normalisation** — no duplication
- **Query efficiency** — `select_related()` fetches related objects in one SQL JOIN

---

## Why Audit Logs?

Audit logs are essential in any enterprise system that handles sensitive data or role-based decisions because:

- **Accountability** — every action has a named actor and timestamp
- **Debugging** — when something goes wrong, you can trace exactly what happened
- **Compliance** — in regulated industries (healthcare, education), audit trails may be legally required
- **Transparency** — admins can see who approved what, and when

In UniCareFlow, audit logs are created via an explicit `log_action()` utility function. This is intentionally simple — no middleware magic — so the flow is easy to reason about and test.

---

## Main Technical Challenges

### 1. Custom User Model Before First Migration
Django requires you to define a custom User model *before* applying any migrations. I had to plan this from the start, configure `AUTH_USER_MODEL = 'accounts.User'` in settings, and delay all migrations until the User model was ready.

### 2. Appointment Time Conflict Validation
Appointments need to check for time conflicts both for the advisor (no double-booking an advisor) and for the student (no double-booking a student). This required careful `clean()` logic that queries existing appointments and excludes the current instance (`exclude(pk=self.pk)`) to handle edits correctly.

### 3. One Decision Per Accommodation Request
The `ApprovalRecord` has a OneToOneField to `AccommodationRequest`. This enforces at the database level that a request can only be reviewed once. I also added a guard in the view using a try/except to give a clear user-facing message.

### 4. Role-Based Access on Every View
Every view has explicit role checks. I implemented `is_role` helper properties on the custom User model so that views read `request.user.is_student` rather than checking the role string directly. This reduces errors and keeps views readable.

### 5. Data Isolation in Dashboard Stats
Dashboard stat counts are scoped to the current user where relevant (e.g., an advisor only sees *their* assigned cases). This required careful use of `filter(assigned_to=request.user)` rather than `.all()`, and I wrote tests specifically to verify this isolation.

---

## How Authentication and Role-Based Access Works

1. User logs in via `/accounts/login/`
2. Django authenticates credentials and creates a session
3. `get_role_redirect(user)` maps their role to the correct dashboard URL
4. Every view is decorated with `@login_required`
5. Every view checks the user's role using the helper property (`request.user.is_student`, etc.)
6. If the role is wrong, the user is redirected with a warning message

No Django Groups or Permissions are used — the custom `role` field and helper properties are simpler and more readable for an interview context.

---

## How Workflow Status Changes Work

Status changes are explicit and intentional — never automatic:

```
SupportRequest.status = PENDING
    ↓ (officer assigns case)
SupportRequest.status = IN_PROGRESS
    ↓ (future: advisor marks resolved)
SupportRequest.status = RESOLVED
```

```
AccommodationRequest.status = SUBMITTED
    ↓ (reviewer approves or rejects)
AccommodationRequest.status = APPROVED or REJECTED
```

The status is updated in the view, alongside the creation of the related record (CaseAssignment or ApprovalRecord). Both are saved in the same request, keeping the data consistent.

---

## What I Would Improve Next

1. **PostgreSQL configuration** for production readiness
2. **Pagination** on all list views — large datasets will break the current simple `.all()` queries
3. **Search and filtering** — officers need to find requests by student name or status quickly
4. **Email notifications** — students should be notified when their request status changes
5. **Session notes** — advisors should be able to write structured notes after each appointment
6. **Object-level permissions** — currently, advisor data isolation is done in view code; Django Guardian or a custom permission system would be more robust
7. **Deployment** — containerise with Docker, deploy to Render or Railway

---

## How This Aligns with Therap BD-Style Software

Therap BD builds enterprise-grade healthcare and care management software. UniCareFlow demonstrates the same core competencies:

| Therap BD Concept | UniCareFlow Implementation |
|---|---|
| **Role-based access control** | 5 roles, enforced in every view |
| **Case management workflow** | Support request → assignment → appointment |
| **Relational data model** | 8 models with FK and OneToOne relationships |
| **Status tracking** | Status fields with defined transition rules |
| **Audit trail** | `AuditLog` records every key action |
| **Form validation** | `clean()` on every model + form-level validation |
| **Testing culture** | 202 tests covering models, views, integrations |
| **Clean Git history** | 13 meaningful commits, one per feature |
| **Documentation** | README, SETUP, FEATURES, WORKFLOWS, DATABASE DESIGN, TESTING |
