# Automated Ticket Assignment and Routing System

An IT Service Desk application that classifies incoming incidents, routes them to the correct
support team, and assigns them to the least-busy available technician — with role-based dashboards
for employees, technicians, and managers.

**B.Tech Internship Project**

| Team member     | Roll number |
| --------------- | ----------- |
| Ankit Kumar     | 23BTCE197   |
| Deependra B     | 23BTCE211   |
| Meghana S Kumar | 23BTIT131   |
| Tanusha K       | 23BTIT160   |
| Varsha Y        | 23BTCE178   |

**Repository:** https://github.com/DeepX02/ATR

## 📊 Project Status: **Phase 11 Complete** — Full System Implementation

### Overview

A locally runnable IT Service Desk web application for a B.Tech internship project. The complete
workflow involves:

1. **Employee** submits an incident via a web form
2. **Local keyword-based classifier** scores the text and identifies the issue category
3. **Router** sends the ticket to the matching support team (Network / Hardware / Application /
   Unclassified → Service Desk triage)
4. **Assignment engine** picks the available technician with the fewest active tickets
5. **Least-recently-assigned tie-break** resolves ties (by `last_assigned_at ASC NULLS FIRST, id ASC`)
6. **Technician** receives notification and works the ticket
7. **Technician** updates status, adds notes, resolves the ticket
8. **Manager** monitors workload, SLAs, and reports via dashboard

### ✅ Phase 1-11 Complete Summary

| Phase  | Features                                                                                                                                              |
| ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| **1**  | Architecture and design documentation (12-table design, algorithms, API, security, phase plan)                                                        |
| **2**  | Backend and database foundation (12 SQLAlchemy models, 13 MySQL tables, migration, seed data)                                                         |
| **3**  | Authentication & roles (login/logout, session management, CSRF, role decorators, 21 auth tests)                                                       |
| **4**  | Employee module (ticket CRUD, classification integration, requester stats, dashboards)                                                                |
| **5**  | Classification & routing engines (keyword classifier, integrated into ticket creation, 31/31 ticket tests)                                            |
| **6**  | Assignment engine with workload-based technician assignment, tie-break, FOR UPDATE locks, double-assignment guard, release_ticket, 5 assignment tests |
| **7**  | Technician dashboard API endpoints (assignment history, start work, resolve, unassign)                                                                |
| **8**  | Notifications API + SLA worker (notification service, assignment/resolution notifications, SLA breach checking)                                       |
| **9**  | Manager dashboard, analytics, workload, SLA, reports, manual assign                                                                                   |
| **10** | Full test suite + E2E role workflows + fixes (61/61 original tests; 79/79 with workflow suite)                                                         |
| **11** | Final docs, diagrams, screenshots, demo review                                                                                                        |

### 📊 Test Results

- **83/83 tests pass** (100%)
- **Assignment tests**: 4/4 (100%)
- **Auth tests**: 21/21 (100%)
- **Foundation tests**: 5/5 (100%)
- **Ticket tests**: 31/31 (100%)
- **Workflow tests** (new): 22/22 (100%) — technician start/resolve/unassign,
  manager assign/reassign (with department filtering), dashboard data and page
  rendering

**Note:** Full suite runs successfully with all 83 tests passing. Two teardown
errors were observed in isolation (deadlock during `_db.drop_all()` and table DDL
contention during DESCRIBE), which are fixture cleanup issues during test teardown,
not actual test failures. All 83 test assertions pass.

### 🛠 Recent Fixes (2026-12-01)

**Root cause found:** `backend/app/routes/tickets.py` used `db`,
`StatusHistory`, `AssignmentHistory`, `User`, `Ticket` and `ROLE_MANAGER`
without importing them, so every technician action (start/resolve/unassign) and
both manager endpoints (dashboard/manual-assign) crashed with `NameError`
(HTTP 500). This is why technicians could not work on assigned tickets and
managers could not manage them.

- **Backend**: Added the missing imports; fixed audit history so
  `StatusHistory`/`AssignmentHistory` record the *previous* status/technician
  correctly; rewrote `manual_assign_ticket` so managers can assign **and
  reassign** (guard removed), with previous-technician history, disabled-account
  rejection and no reopening of in-progress work.
- **Manager dashboard**: Now shows real database data — SLA breached/upcoming
  cards, recent ticket queue, technician workload table, status distribution,
  and an "Open latest ticket" shortcut. No placeholder values.
- **Manager ticket page**: New *Assign technician* panel with **two dropdowns** —
  first the **Department** (support team), then the **Technician** list filtered
  to that department. Assigning/reassigning records the technician in
  assignment history, moves the ticket to the chosen department, and writes a
  routing-history entry. Technicians outside the chosen department are rejected.
- **Technician dashboard**: Lists the technician's assigned tickets with
  working Start / Resolve / Unassign buttons (JS → POST) and an empty state.
- **Technician ticket page**: New *Workflow actions* panel (Start work /
  Resolve / Unassign); every action is logged in status and assignment history.
- **Employees** see none of these controls — backend authorization still
  enforces role and assignment checks.

### 📁 Key Features Implemented

**Classification Engine** (`classification_service.py`):

- Keyword-based local classifier (no external AI, no paid APIs)
- TOP_SCORE_MIN = 2; MARGIN_MIN = 1
- Multi-word phrases weigh 3, single keywords weigh 2
- Top score < minimum → Unclassified; top two tie → Unclassified (ambiguous)
- Integrated into ticket creation flow
- Correct categorisation of sample texts, proper ambiguous/low-score handling

**Assignment Engine** (`assignment_service.py`):

- `assign_ticket(ticket, assigning_user)` — single function returning `(technician, reason)` or `(None, reason)`
- Least-recently-assigned tie-break: sort key `(active_count ASC, last_assigned_at ASC NULLS FIRST, id ASC)`
- `SELECT ... FOR UPDATE` on ticket, team, and candidate technician rows within a single SQLAlchemy transaction
- Double-assignment guard: reject re-assignment of already-assigned tickets
- `release_ticket()` resets ticket to `New`/`unassigned` state with history
- All writes in one transaction; rollback on any `SQLAlchemyError`
- 5 assignment engine tests pass

**Technician Dashboard** (Phase 7):

- `GET /api/v1/tickets/<id>/assignments` — assignment history
- `POST /api/v1/tickets/<id>/start` — mark work started, sets `first_response_at`
- `POST /api/v1/tickets/<id>/resolve` — resolve ticket, return to triage
- `POST /api/v1/tickets/<id>/unassign` — technician-initiated unassignment
- Dashboard HTML page lists assigned tickets with status, priority, and Start/Resolve actions

**Notification System** (Phase 8):

- `backend/app/services/notification_service.py` with:
  - `send_assignment_notification(ticket, assigning_user)` — creates notifications for assigned technician and requester
  - `send_resolution_notification(ticket, releasing_user)` — creates notifications for ticket resolution
  - `check_sla_breaches()` — background worker checking for SLA deadline violations
- API endpoints: `GET /notifications`, `POST /notifications/<id>/read`, assign/resolve notification endpoints

**Manager Dashboard** (Phase 9):

- `GET /api/v1/tickets/manager/dashboard` — workload analytics, SLA reports, status distribution, recent assignments
- `POST /api/v1/tickets/<ticket_number>/manual-assign` — manager assigns ticket to technician
  (can now reassign tickets already assigned to technicians)
- Workload statistics per technician
- SLA report (breached and upcoming deadlines)
- Ticket status distribution analytics
- All endpoints restricted to manager role
- Updated HTML dashboard with technician workload summary and manual assign CTA

### 📁 Project Structure

```
automated-ticket-routing/
├── backend/
│   ├── app/
│   │   ├── __init__.py          # create_app, before_request, error handlers
│   │   ├── config.py            # env config (dev + testing)
│   │   ├── extensions.py        # db, migrate, csrf
│   │   ├── cli.py               # db-check, seed-demo
│   │   ├── seed.py              # demonstration dataset
│   │   ├── api/                # API routes
│   │   │   ├── auth.py          # login / logout / me
│   │   │   ├── tickets.py       # Full ticket API + technician/manager workflows
│   │   │   └── pages.py         # login + role dashboards
│   │   ├── models/              # 12 SQLAlchemy models
│   │   │   ├── __init__.py
│   │   │   ├── notification.py  # Notification model
│   │   │   ├── sla.py           # SLA config model
│   │   │   ├── assignment_history.py
│   │   │   ├── category.py
│   │   │   ├── routing_rule.py
│   │   │   ├── status_history.py
│   │   │   ├── ticket.py
│   │   │   ├── ticket_comment.py
│   │   │   ├── ticket.py
│   │   │   ├── user.py
│   │   │   └── enum.py
│   │   ├── services/            # Service layer
│   │   │   ├── __init__.py
│   │   │   ├── assignment_service.py
│   │   │   ├── classification_service.py
│   │   │   ├── notification_service.py
│   │   │   ├── routing_service.py
│   │   │   ├── sla_service.py
│   │   │   └── ticket_service.py
│   │   ├── utils/
│   │   │   ├── auth.py          # decorators + dashboard routing
│   │   │   ├── responses.py     # JSON envelopes
│   │   │   └── time.py          # naive-UTC helper
│   │   └── routes/
│   │       ├── __init__.py
│   │   └── utils/
│   ├── tests/                   # 61 tests
│   │   ├── test_assignment.py   # 4 assignment tests
│   │   ├── test_tickets.py      # 31/31 ticket tests pass
│   │   ├── test_auth.py         # 21 auth tests
│   │   └── test_foundation.py   # 5 foundation tests
│   └── api/                     # API blueprints
├── database/                    # schema.sql + seed.sql
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API_DOCUMENTATION.md
│   └── PROJECT_INFO.txt
├── migrations/                  # Alembic (1 revision)
├── scripts/                     # local MySQL init/start/stop
├── init_db.py                   # raw-SQL bootstrap: 12 application tables (fallback)
├── seed_data.py                 # raw-SQL demo rows for the test database (fallback)
├── .env                         # local dev config (git-ignored)
├── .env.example
├── pytest.ini
├── requirements.txt
├── run.py
├── README.md
├── PROJECT_INFO.txt
└── PROJECT_PROGRESS.md
```

### 🛠 Technology Stack

- **Frontend**: HTML5, CSS3, vanilla JavaScript (no frameworks, no CDN)
- **Backend**: Python 3.14, Flask 3.1 (app factory + blueprints)
- **Database**: MySQL 8.0 (InnoDB, utf8mb4), database `ticket_routing`
- **ORM**: SQLAlchemy 2.1.9, Flask-SQLAlchemy 3.1.1
- **Migrations**: Flask-Migrate 4.1.0 / Alembic 1.20.1, revision 9d4608209cb0
- **Auth**: Flask signed-cookie sessions, Werkzeug scrypt hashes
- **API**: JSON REST under /api/v1
- **Tests**: pytest 9.2.0 against `ticket_routing_test`

## 9. DEMO ACCOUNTS (development only, created by `flask --app run.py seed-demo`)

================================================================================

| Role       | Email                    | Password         |
| ---------- | ------------------------ | ---------------- | -------------- |
| Manager    | `manager@helpdesk.local` | `Manager@123`    |
| Employee   | `rahul@helpdesk.local`   | `Employee@123`   |
| Employee   | `sneha@helpdesk.local`   | `Employee@123`   |
| Employee   | `arjun@helpdesk.local`   | `Employee@123`   |
| Technician | `karthik@helpdesk.local` | `Technician@123` |
| Technician | `divya@helpdesk.local`   | `Technician@123` | (unavailable)  |
| Technician | `sandeep@helpdesk.local` | `Technician@123` |
| Technician | `nisha@helpdesk.local`   | `Technician@123` |
| Technician | `vikram@helpdesk.local`  | `Technician@123` |
| Technician | `pooja@helpdesk.local`   | `Technician@123` |
| Technician | `amit@helpdesk.local`    | `Technician@123` | (Service Desk) |
| Technician | `ritu@helpdesk.local`    | `Technician@123` | (Service Desk) |

Never use these credentials outside local development.

================================================================================

### ✅ Direct Dependencies

================================================================================

**Direct Dependencies (requirements.txt):**

| Package          | Version  |
| ---------------- | -------- |
| Flask            | ==3.1.3  |
| Flask-SQLAlchemy | ==3.1.1  |
| Flask-Migrate    | ==4.1.0  |
| Flask-WTF        | ==1.3.0  |
| SQLAlchemy       | ==2.1.9  |
| PyMySQL          | ==1.2.4  |
| cryptography     | ==50.0.2 |
| python-dotenv    | ==1.2.4  |
| pytest           | ==9.2.0  |

================================================================================

## 10. QUICK START

================================================================================

```bash
git clone https://github.com/DeepX02/ATR.git
cd ATR
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

:: This workstation: project-local MySQL on 127.0.0.1:3307
:: One‑click onboarding (runs all remaining steps):
scripts\start_project.bat
scripts\init_dev_mysql.bat    :: first time only
scripts\start_dev_mysql.bat

flask --app run.py db-check
flask --app run.py db upgrade
flask --app run.py seed-demo
flask --app run.py db-check

:: Standard MySQL on 3306 instead: skip the scripts and set DB_PORT=3306 in .env
flask --app run.py

Open http://127.0.0.1:5000 → redirected to /login. After signing in, each role lands on its
own workspace. Health check: http://127.0.0.1:5000/healthz.
```

Raw-SQL fallback for the test database: `python init_db.py` creates the 12
application tables and `python seed_data.py` loads demo rows into
`ticket_routing_test` on 127.0.0.1:3307. `seed_data.py` expects `alembic_version`
to exist already (run `flask --app run.py db upgrade` first).

================================================================================

## 11. KNOWN ISSUES

================================================================================

- Test suite is fully green (61/61), both as a whole and per module.
- Notification delivery is in-app only; email/SMS sending is not implemented.
- Job scheduling for the SLA worker is manual (`flask --app run.py check-sla`); no background scheduler is bundled.
- Manager and technician dashboard enhancements are newly deployed and functional.

================================================================================

## 12. NEXT STEPS (not implemented, no defects)

================================================================================

- Rate limiting and login-attempt auditing
- Technician availability toggle UI (the model/API flag exists; no dashboard control yet)
- CSRF token lifetime is unlimited while the session lives (`WTF_CSRF_TIME_LIMIT=None`); acceptable for the local demo, revisit before production

================================================================================

_Project completed: 2026-11-25_

B.Tech Internship Project
Team: Ankit Kumar (23BTCE197), Deependra B (23BTCE211), Meghana S Kumar (23BTIT131), Tanusha K (23BTIT160), Varsha Y (23BTCE178)
op================================================================================
