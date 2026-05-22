# UniCareFlow — Role Permissions Reference

This document describes what each user role can and cannot do in the UniCareFlow system.

---

## Role Overview

| Role | Description |
|---|---|
| **Student** | A university student who submits support and accommodation requests |
| **Support Officer** | Receives and manages incoming support requests; assigns cases to advisors |
| **Advisor** | Receives assigned cases; schedules and conducts appointments with students |
| **Reviewer** | Reviews accommodation requests and makes approve/reject decisions |
| **Admin** | Full system visibility; accesses all data, audit logs, and Django admin panel |

---

## Detailed Permissions Matrix

### Student

| Area | Can Access | Cannot Access |
|---|---|---|
| Registration and login | ✅ Own account | — |
| Student dashboard | ✅ Own stats only | Other students' data |
| Student profile | ✅ Create and update own profile | Other students' profiles |
| Support requests | ✅ Submit new request | View other students' requests |
| Support requests | ✅ View own requests | Assign cases |
| Appointments | ✅ View own appointments | Schedule appointments |
| Accommodation requests | ✅ Submit new request | View other students' requests |
| Accommodation requests | ✅ View own requests and decisions | Review/approve/reject |
| All support requests | ❌ | Officer/admin only |
| All accommodations | ❌ | Reviewer/admin only |
| Audit logs | ❌ | Admin only |
| Django admin panel | ❌ | Admin only |

---

### Support Officer

| Area | Can Access | Cannot Access |
|---|---|---|
| Officer dashboard | ✅ Pending/active/resolved counts | Student data |
| All support requests | ✅ View all | Submit support requests |
| Case assignment | ✅ Assign any pending request to an advisor | — |
| All appointments | ✅ View all | Schedule appointments |
| Accommodation requests | ❌ | Reviewer/admin only |
| Audit logs | ❌ | Admin only |

---

### Advisor

| Area | Can Access | Cannot Access |
|---|---|---|
| Advisor dashboard | ✅ Own assigned cases and appointment stats | Other advisors' data |
| Assigned cases | ✅ View own assigned cases only | Cases assigned to other advisors |
| Appointment scheduling | ✅ Schedule for own assigned cases | Schedule for unassigned cases |
| Own appointments | ✅ View own appointments | Other advisors' appointments |
| Support requests | ✅ View requests assigned to them | All other requests |
| Accommodation requests | ❌ | Reviewer/admin only |
| Audit logs | ❌ | Admin only |

---

### Reviewer

| Area | Can Access | Cannot Access |
|---|---|---|
| Reviewer dashboard | ✅ Submitted/approved/rejected/under-review counts | — |
| All accommodation requests | ✅ View all | Submit accommodation requests |
| Review accommodation | ✅ Approve or reject with a written note | Review already-decided requests |
| Accommodation detail | ✅ View details and approval record | — |
| Support requests | ❌ | Officer/admin only |
| Appointments | ❌ | Student/advisor/officer/admin only |
| Audit logs | ❌ | Admin only |

---

### Admin

| Area | Can Access | Cannot Access |
|---|---|---|
| Admin dashboard | ✅ All system-wide stats | — |
| All support requests | ✅ View all | — |
| Case assignment | ✅ Assign cases | — |
| All appointments | ✅ View all | — |
| All accommodation requests | ✅ View all | — |
| Review accommodation | ✅ Approve or reject | — |
| Audit logs | ✅ Full audit log list and detail | — |
| Django admin panel | ✅ Full model management | — |
| Student dashboard, profiles | ❌ (redirected to admin dashboard) | — |

---

## How Role Enforcement Works

Role enforcement is implemented in every view using Django's `@login_required` decorator and explicit role checks:

```python
@login_required
def submit_support_request_view(request):
    if not request.user.is_student:
        messages.warning(request, 'You do not have permission to access this page.')
        return redirect('accounts:login')
    # ... view logic
```

The `User` model exposes clean helper properties:

```python
@property
def is_student(self):
    return self.role == self.Role.STUDENT

@property
def is_advisor(self):
    return self.role == self.Role.ADVISOR

# ... and so on for each role
```

This keeps view logic readable and avoids hardcoding role strings throughout the codebase.
