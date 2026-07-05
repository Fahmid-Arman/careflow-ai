# Demo Guide

How to seed the synthetic dataset, walk through the product, and capture the repository screenshots.

## Seeded staff accounts

| Role | Username |
|------|----------|
| Admin | `cf_admin` |
| Front Desk | `cf_frontdesk` |
| Triage Nurse | `cf_triage` |
| Doctor | `cf_provider_1` (a second doctor, `cf_provider_2`, also exists) |
| Diagnostics | `cf_diagnostic` |

Password for all accounts: `careflow-demo-123`. These are synthetic accounts that exist only in locally seeded databases.

## Seeding data

Docker Compose:

```bash
docker compose exec backend python manage.py seed_clinic_demo_data --reset
```

Local backend:

```bash
python manage.py seed_clinic_demo_data --reset
```

The command is idempotent; `--reset` deletes only the demo records (by code prefix) and recreates them with fresh timestamps. Visit arrival times are staggered across the last hour and the emergency case keeps top priority, so queues and dashboards look realistic immediately after a reset. **Re-run `--reset` right before capturing screenshots** so all data is dated today.

## Suggested walkthrough

1. **Login** as `cf_admin` — lands on the operations dashboard with live KPIs.
2. **Queue** — emergency visit first (Emergency tier badge), staggered enqueue times, department/lane/state filters.
3. Sign out, **login as `cf_frontdesk`** — run Intake: search a patient (try "Zara"), or register a new one, create a visit, classify it, mark it waiting.
4. Open the new visit's **detail page** — classification, queue position, wait estimate, and flow panels.
5. Sign out, **login as `cf_diagnostic`** — open the **Flow Board**; advance a diagnostic step (Start → Complete). Note doctor-type steps show "View only for your role."
6. Back as `cf_admin`, open a visit and **record an override** (mandatory reason) — it appears in the Staff Overrides history.
7. Try `/dashboard` as `cf_provider_1` — the **Access restricted** state renders instead of the page.

## Screenshot capture

Settings:

- Browser: Chrome
- Window: 1440 × 900 (or 1000) px
- Zoom: 90–100%
- Hide the bookmarks bar
- Fresh data: run `seed_clinic_demo_data --reset` first

Save files to `docs/screenshots/` with these names:

| File | Signed in as | Route | Must show |
|------|--------------|-------|-----------|
| `01-login.png` | (logged out) | `/login` | Product login card, synthetic-environment note, no credentials |
| `02-dashboard.png` | Admin | `/dashboard` | KPI cards with non-zero today data, department load, lane breakdown |
| `03-queue.png` | Admin or Doctor | `/queue` | Emergency-first ordering, varied enqueued times, filters |
| `04-intake.png` | Front Desk | `/intake` | Four-step intake workflow (patient step active) |
| `05-visit-detail.png` | Admin | `/visits/<id>` | Header plus classification, queue & priority, wait, flow panels |
| `06-flow-board.png` | Diagnostics | `/flow` | Status columns, step cards, role-aware advance buttons and "view only" notes |
| `07-override-audit.png` | Admin | `/visits/<id>` | Staff Overrides section with a recorded decision |
| `08-role-access.png` | Front Desk or Doctor | `/flow` or `/dashboard` | Access restricted state |

Tip for `07`: record an override first (walkthrough step 6) so the history is non-empty. For `08`, navigate to the blocked route directly via the URL bar.
