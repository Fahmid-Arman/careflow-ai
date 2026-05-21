# UniCareFlow

**UniCareFlow — Student Support and Accommodation Management System**

A Django-based web application that organises the student support process at a university.
Students submit support and accommodation requests. Support officers assign cases to advisors.
Advisors schedule appointments and write session notes. Reviewers approve or reject accommodation
requests. Admins have full visibility over all activity and audit logs.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.x |
| Framework | Django |
| Database | PostgreSQL (SQLite during early development) |
| Templates | Django Templates + Bootstrap 5 |
| Auth | Django Auth / Groups / Permissions |
| ORM | Django ORM |
| Testing | Django TestCase / pytest-django |
| Environment | python-dotenv |

---

## Project Structure

```
UniCareFlow/
├── config/             # Django project settings, urls, wsgi, asgi
├── accounts/           # Custom User model, login, logout, registration
├── students/           # StudentProfile model and views
├── cases/              # SupportRequest, CaseAssignment models and views
├── appointments/       # Appointment and SessionNote models and views
├── accommodations/     # AccommodationRequest and ApprovalRecord models and views
├── audit/              # AuditLog model and utility functions
├── dashboard/          # Role-specific dashboards
├── templates/          # HTML templates
│   ├── base/           # base.html
│   ├── accounts/
│   └── dashboard/
├── static/
│   ├── css/            # style.css
│   └── js/
├── docs/               # Project documentation
│   └── PROJECT_PLAN.md
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Local Setup Instructions

> These instructions will be completed in a later commit once the full project is built.

**Prerequisites:**
- Python 3.10+
- pip
- PostgreSQL (optional for early development)
- Git

**Steps:**

```bash
# 1. Clone the repository
git clone <repo-url>
cd UniCareFlow

# 2. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate      # macOS / Linux
.venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment variables
cp .env.example .env
# Edit .env with your actual SECRET_KEY and database settings

# 5. Run migrations (only after custom User model is added in Commit 3)
python manage.py migrate

# 6. Create a superuser
python manage.py createsuperuser

# 7. Run the development server
python manage.py runserver
```

---

## Current Status

| Commit | Description | Status |
|---|---|---|
| 1 | Add initial project plan (`docs/PROJECT_PLAN.md`) | ✅ Done |
| 2 | Initialize Django project and app structure | ✅ Done |
| 3 | Create custom User model with role field | ⬜ Pending |
| 4 | Implement login, logout, registration views | ⬜ Pending |
| 5 | Create StudentProfile model and form | ⬜ Pending |
| 6 | Create SupportRequest model and student submit view | ⬜ Pending |
| 7 | Add CaseAssignment and officer assign view | ⬜ Pending |
| 8 | Create Appointment and SessionNote models and views | ⬜ Pending |
| 9 | Create AccommodationRequest and ApprovalRecord models | ⬜ Pending |
| 10 | Implement AuditLog and wire into all views | ⬜ Pending |

---

## ⚠️ Important Note on Migrations

**Do NOT run `python manage.py migrate` until the custom `User` model is created
in the `accounts` app (Commit 3).**

Django requires the custom User model to be defined before any migrations are applied.
Running migrations before this step will create tables using the default `auth.User` model,
which will cause conflicts when switching to a custom model later.

---

## Documentation

Full project planning document: [`docs/PROJECT_PLAN.md`](docs/PROJECT_PLAN.md)

---

*Portfolio project built to demonstrate Django, relational database design,
role-based access control, and enterprise-style workflows.*
*Target: Therap BD — Software Engineer / Associate Software Engineer*
