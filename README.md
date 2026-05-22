# UniCareFlow — Student Support and Accommodation Management System

> A Django-based role-based workflow system for managing university student support, case assignment, appointment scheduling, accommodation requests, and audit logging.

---

## 🎯 Problem Statement

University student support processes are often fragmented — handled through emails, paper forms, and manual office visits, with no central tracking, no accountability trail, and no clear status visibility for students.

**UniCareFlow** organises this process into a structured, role-based, auditable digital workflow. Each user role has a clearly defined set of responsibilities and a tailored dashboard. Every significant action is recorded in an audit log for accountability.

---

## ✨ Why This Project

This project was built as a portfolio piece for **entry-level Software Engineer / Associate Software Engineer** roles with a focus on:

- **Personal relevance** — as a student, I have experienced fragmented university support processes firsthand
- **Technical alignment** — this project covers the exact concepts assessed in enterprise software roles: role-based access control, relational data design, workflow state machines, validation, audit logs, and a comprehensive test suite
- **Target company fit** — Therap BD and similar companies build care workflow and case management systems; this project directly mirrors that domain

---

## 🛠 Tech Stack

| Layer         | Technology                              |
|---------------|-----------------------------------------|
| Language      | Python 3.10+                            |
| Framework     | Django 4.x                              |
| Database      | SQLite (development) / PostgreSQL-ready |
| Templates     | Django Templates + Bootstrap 5          |
| Auth          | Custom Django User model + decorators   |
| ORM           | Django ORM                              |
| Testing       | Django `TestCase`                       |
| Environment   | `python-dotenv`                         |

---

## 🚀 Key Features

| Feature | Description |
|---|---|
| **Role-Based Dashboards** | 5 distinct roles, each with a tailored dashboard showing live stats |
| **Custom User Model** | Extended Django User with a `role` field and `is_role` helper properties |
| **Student Profile** | Students can create and update an academic profile |
| **Support Request Submission** | Students submit categorised support requests |
| **Case Assignment** | Support Officers assign pending cases to Advisors |
| **Appointment Scheduling** | Advisors schedule appointments with time-conflict prevention |
| **Accommodation Requests** | Students request academic accommodations |
| **Reviewer Approval Workflow** | Reviewers/Admins approve or reject accommodations with a written decision note |
| **Audit Logging** | Every key action is recorded with actor, target, and timestamp |
| **Live Dashboard Stats** | All dashboards show real-time counts from the database |
| **202 Passing Tests** | Full test coverage across all 7 apps |

---

## 👤 User Roles

| Role | Responsibilities |
|---|---|
| **Student** | Submit support/accommodation requests, view own appointments |
| **Support Officer** | Review incoming requests, assign cases to advisors |
| **Advisor** | Manage assigned cases, schedule appointments |
| **Reviewer** | Review accommodation requests, approve or reject with a written note |
| **Admin** | Full system visibility, audit logs, all data |

---

## 🔄 Main Workflows

### 1. Support Request Workflow
```
Student submits request → Officer reviews → Officer assigns to Advisor →
Advisor schedules appointment → Case managed to resolution
```

### 2. Accommodation Approval Workflow
```
Student submits accommodation request → Reviewer reviews →
Reviewer approves/rejects with note → Student sees decision
```

### 3. Audit Trail
```
Every key action (submit, assign, schedule, approve, reject) →
AuditLog entry created automatically → Admin reviews audit log
```

---

## 📦 Project Structure

```
UniCareFlow/
├── config/           # Django project settings, urls, wsgi, asgi
├── accounts/         # Custom User model, login, logout, registration
├── students/         # StudentProfile model and views
├── cases/            # SupportRequest + CaseAssignment models and views
├── appointments/     # Appointment model and views
├── accommodations/   # AccommodationRequest + ApprovalRecord models and views
├── audit/            # AuditLog model + log_action() utility
├── dashboard/        # Role-specific dashboards with live stats
├── templates/        # HTML templates (base, per-app)
│   ├── base/
│   ├── accounts/
│   ├── students/
│   ├── cases/
│   ├── appointments/
│   ├── accommodations/
│   ├── audit/
│   └── dashboard/
├── static/
│   └── css/          # style.css
├── docs/             # Project documentation
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## ⚙️ Installation and Setup

### Prerequisites
- Python 3.10+
- pip
- Git

### Steps

```bash
# 1. Clone the repository
git clone <repo-url>
cd UniCareFlow

# 2. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment variables
cp .env.example .env
# Edit .env — set SECRET_KEY=any-random-string, DEBUG=True

# 5. Run migrations
python manage.py migrate

# 6. Create a superuser
python manage.py createsuperuser
# In /admin/, set role=ADMIN for your superuser

# 7. Start the development server
python manage.py runserver
# Open: http://127.0.0.1:8000
```

> See [`docs/SETUP.md`](docs/SETUP.md) for detailed setup instructions and troubleshooting.

---

## 👥 Demo Users

You can generate sample users and workflow data instantly for local testing:

```bash
python manage.py seed_demo_data
```

This will create the following accounts (password for all is `DemoPass123!`):

| Role | Username |
|---|---|
| Student | `student_demo` |
| Support Officer | `officer_demo` |
| Advisor | `advisor_demo` |
| Reviewer | `reviewer_demo` |
| Admin | `admin_demo` |

Alternatively, users can be created manually through the `/accounts/register/` page, and an Admin can set their roles via `/admin/`.

---

## 🧪 Running Tests

```bash
# Run all tests
python manage.py test

# Run tests for a specific app
python manage.py test cases
python manage.py test accommodations

# Run with verbose output
python manage.py test --verbosity=2
```

**Latest status: 202 tests passing across all 7 apps.**

| App | Test Count |
|---|---|
| accounts | 21 |
| students | 13 |
| cases | 40 |
| appointments | 30 |
| accommodations | 52 |
| audit | 18 |
| dashboard | 28 |
| **Total** | **202** |

> See [`docs/TESTING.md`](docs/TESTING.md) for full details.

---

## 🗄️ Database Design

The project uses a fully relational schema with Django ORM:

| Model | Purpose |
|---|---|
| `User` | Custom user with role field |
| `StudentProfile` | One-to-one extended student data |
| `SupportRequest` | Student-submitted support case |
| `CaseAssignment` | Officer assigns request to advisor |
| `Appointment` | Advisor schedules meeting for case |
| `AccommodationRequest` | Student academic accommodation request |
| `ApprovalRecord` | Reviewer decision on accommodation |
| `AuditLog` | Immutable record of all key actions |

> See [`docs/DATABASE_DESIGN.md`](docs/DATABASE_DESIGN.md) for the full schema and ERD.

---

## 📸 Screenshots

Screenshots of the UI and workflows are available in the [`screenshots/`](screenshots/) directory.

See [`docs/SCREENSHOTS.md`](docs/SCREENSHOTS.md) for a guide on capturing the full workflow.

---

## 🔮 Future Improvements

- PostgreSQL production configuration
- Pagination, search, and filtering on all list views
- Email notifications for status changes
- CSV export of reports
- Deployment to Render / Railway / AWS
- Object-level permissions (student can only see own data)
- Session notes by advisors
- Improved UI polish and mobile responsiveness

---

## 💼 Interview Value

This project demonstrates:

| Concept | How it's shown |
|---|---|
| **OOP** | Model classes, method encapsulation, `clean()` validation |
| **Relational DB Design** | 8 models with FK and OneToOne relationships |
| **MVC/MVT Architecture** | Django apps with models, views, forms, templates |
| **RBAC** | 5 roles with enforced access in every view |
| **Business Workflow** | Status transitions: PENDING → IN_PROGRESS → RESOLVED |
| **Validation** | `clean()` on every model; form validation |
| **Auditability** | AuditLog records every key action with actor + timestamp |
| **Testing** | 202 tests across all apps |
| **Clean Git History** | 13 meaningful commits, one per feature |

> See [`docs/INTERVIEW_NOTES.md`](docs/INTERVIEW_NOTES.md) for a full interview preparation guide.

---

## 📚 Documentation

| Document | Description |
|---|---|
| [`docs/SETUP.md`](docs/SETUP.md) | Detailed local setup guide |
| [`docs/FEATURES.md`](docs/FEATURES.md) | Feature list by module |
| [`docs/ROLE_PERMISSIONS.md`](docs/ROLE_PERMISSIONS.md) | Role access matrix |
| [`docs/WORKFLOWS.md`](docs/WORKFLOWS.md) | Step-by-step workflow descriptions |
| [`docs/DATABASE_DESIGN.md`](docs/DATABASE_DESIGN.md) | Schema, relationships, and ERD |
| [`docs/TESTING.md`](docs/TESTING.md) | Test coverage and run instructions |
| [`docs/INTERVIEW_NOTES.md`](docs/INTERVIEW_NOTES.md) | Interview preparation guide |
| [`docs/PROJECT_PLAN.md`](docs/PROJECT_PLAN.md) | Original project plan |

---

*Portfolio project — built to demonstrate Django, relational database design, role-based access control, and enterprise-style workflows.*  
*Target: Therap BD — Software Engineer / Associate Software Engineer*
