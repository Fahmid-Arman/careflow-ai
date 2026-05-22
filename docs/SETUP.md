# UniCareFlow — Local Setup Guide

This guide explains how to set up the UniCareFlow project on your local machine from scratch.

> **Important note on the custom User model:**
> This project uses a **custom User model** (`accounts.User`) instead of Django's default `auth.User`.
> `AUTH_USER_MODEL = 'accounts.User'` was configured in `config/settings.py` **before** the first
> migration was ever run. This is a Django requirement — you must define your custom User model
> before applying any migrations, otherwise switching later causes conflicts.

---

## Prerequisites

Make sure you have the following installed before starting:

| Tool | Minimum Version | Check command |
|---|---|---|
| Python | 3.10+ | `python3 --version` |
| pip | Latest | `pip --version` |
| Git | Any recent | `git --version` |
| PostgreSQL *(optional for now)* | 14+ | `psql --version` |

---

## Step-by-Step Setup

### Step 1 — Clone the repository

```bash
git clone <your-repo-url>
cd UniCareFlow
```

---

### Step 2 — Create a virtual environment

A virtual environment keeps your project's packages separate from your system Python.

```bash
python3 -m venv .venv
```

---

### Step 3 — Activate the virtual environment

**macOS / Linux:**
```bash
source .venv/bin/activate
```

**Windows:**
```bash
.venv\Scripts\activate
```

You should see `(.venv)` at the start of your terminal prompt when it is active.

---

### Step 4 — Install dependencies

```bash
pip install -r requirements.txt
```

This installs Django, psycopg2-binary, and python-dotenv.

---

### Step 5 — Set up environment variables

```bash
cp .env.example .env
```

Open `.env` in your editor and fill in at minimum:

```
SECRET_KEY=any-long-random-string-here
DEBUG=True
```

You do **not** need to fill in the database settings yet — the project uses SQLite by default during development.

> ⚠️ Never commit your `.env` file. It is already listed in `.gitignore`.

---

### Step 6 — Run migrations

This creates all the database tables, including the custom `accounts_user` table.

```bash
python manage.py migrate
```

Expected output ends with:
```
Applying accounts.0001_initial... OK
```

---

### Step 7 — Create a superuser

This creates an admin account you can use to log into `/admin/`.

```bash
python manage.py createsuperuser
```

You will be prompted for:
- Username
- Email address
- Password

After logging in to `/admin/`, you can manually set the `role` field for any user.

---

### Step 8 — Run the development server

```bash
python manage.py runserver
```

Open your browser and go to: [http://127.0.0.1:8000](http://127.0.0.1:8000)

Admin panel: [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/)

---

### Step 9 — Seed Demo Data (Optional)

To instantly generate demo users and sample workflow data for local testing, run:

```bash
python manage.py seed_demo_data
```

This creates 5 demo users (`student_demo`, `officer_demo`, `advisor_demo`, `reviewer_demo`, `admin_demo`) with the password `DemoPass123!`.

---

### Step 10 — Run the test suite

To run all tests:
```bash
python manage.py test
```

To run only the accounts app tests:
```bash
python manage.py test accounts --verbosity=2
```

Expected result:
```
Ran 202 tests in X.XXs
OK
```

---

## Project Structure Quick Reference

```
UniCareFlow/
├── config/          # Django settings, urls, wsgi
├── accounts/        # Custom User model + auth
├── students/        # Student profile
├── cases/           # Support requests and case assignment
├── appointments/    # Appointments and session notes
├── accommodations/  # Accommodation requests and approvals
├── audit/           # Audit log
├── dashboard/       # Role-based dashboards
├── templates/       # HTML templates
├── static/          # CSS and JS
├── docs/            # Documentation
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Common Issues

| Problem | Solution |
|---|---|
| `ModuleNotFoundError: No module named 'django'` | Virtual environment is not activated. Run `source .venv/bin/activate` |
| `django.db.utils.OperationalError` on migrate | Delete `db.sqlite3` and run `migrate` again (dev only) |
| Static files not loading | Make sure `DEBUG=True` in `.env` during development |
| Admin shows default User instead of custom User | Confirm `AUTH_USER_MODEL = 'accounts.User'` is in `settings.py` |

---

*Last updated: 2026-05-22*
*UniCareFlow — Student Support and Accommodation Management System*
