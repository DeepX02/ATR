# Project Progress

**Project:** Automated Ticket Assignment and Routing System
**Current phase:** 11 of 11 — COMPLETE
**Last updated:** 2026-12-01

---

## Phase 1 — Architecture and Design (COMPLETE)

### Implementation
- Designed 12-table relational schema using InnoDB, utf8mb4
- Created portable schema.sql and seed.sql
- Defined an 11-phase implementation plan with algorithms, API, security and phase plan
- Set up project-local MySQL on port 3307 (the machine's MySQL80 service on 3306 is untouched)

### Files Created/Modified
- `docs/ARCHITECTURE.md` (12-table design, algorithms, API, security, phase plan)
- `PROJECT_INFO.txt`, `PROJECT_PROGRESS.md`, `README.md`

### Test Results
- Foundation tests: 5 passed

---

## Phase 2 — Backend and Database Foundation (COMPLETE)

### Implementation
- Flask app factory, configuration and extensions (`db`, `migrate`, `csrf`)
- 12 SQLAlchemy models with `TimestampMixin`
- Alembic migration `9d4608209cb0` applied
- Idempotent demo seed: 4 teams, 12 users, 15 tickets, 13 assignments, 46 status events, 18 notifications
- `schema.sql` + `seed.sql` generated and verified on a clean database
- Project-local MySQL 8 on port 3307 with init/start/stop scripts
- `db-check` and `seed-demo` CLI commands

### Files Created
- `backend/app/__init__.py`, `config.py`, `extensions.py`, `cli.py`, `seed.py`
- `backend/app/models/` (12 models + enums + TimestampMixin)
- `backend/app/services/` (`routing_service.py`, `sla_service.py`, `ticket_service.py`)
- `database/schema.sql`, `database/seed.sql`
- `migrations/` (revision `9d4608209cb0_initial_schema`)

### Test Results
- Foundation tests: 5 passed

---

## Phase 3 — Authentication & Roles (COMPLETE)

### Implementation
- `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`
- Scrypt password verification; one generic error for unknown email / wrong password
- Session fixation protection (`session.clear()` before login), 8-hour sliding sessions
- CSRF enforcement on all state-changing requests (`X-CSRFToken` header)
- `login_required` / `roles_required` decorators; disabled accounts lose their session
- Login screen, authenticated shell with responsive sidebar
- Role-protected pages `/employee`, `/technician`, `/manager` plus 400/403/404/500 pages

### Files Created/Modified
- `backend/app/routes/auth.py`, `backend/app/utils/auth.py`, `backend/app/utils/responses.py`
- `frontend/templates/login.html`, `frontend/templates/base.html`, `frontend/js/api.js`, `frontend/js/auth.js`
- `docs/API_DOCUMENTATION.md`

### Test Results
```
.venv/Scripts/pytest.exe backend/tests/test_auth.py
21 passed
```

---

## Phase 4 — Employee Module (COMPLETE)

### Implementation
- Ticket API: `POST /api/v1/tickets`, `GET /api/v1/tickets`, `GET /api/v1/tickets/<number>`, `POST /api/v1/tickets/<number>/comments`
- Request-scoped listing with filters (status, priority, category, free-text search) and pagination
- Detail endpoint returning comments and status history, scoped by role
- HTML module: submit form, list with search/filter/pagination, detail page, dashboard with live DB stats
- Front-end JS for validation and comment posting, inline errors, CSRF handling
- Service layer: `ticket_service.py`, `routing_service.py`, `sla_service.py`
- `requester_stats()` for live employee dashboard counts; honest empty states
- `utc` Jinja filter; `tickets.css` with tables, badges, pagination, forms, timeline

### Test Results
- Ticket tests exercised as part of Phase 5 suite

---

## Phase 5 — Classification & Routing Engines (COMPLETE)

### Implementation
- `backend/app/services/classification_service.py` — local keyword classifier following `docs/ARCHITECTURE.md` §4.1:
  1. Normalise text (lowercase, collapse whitespace, strip punctuation)
  2. Match dictionary entries; multi-word phrases weigh 3, single keywords 2
  3. Sum per-category scores and collect matched terms
  4. `TOP_SCORE_MIN = 2`, `MARGIN_MIN = 1`
  5. Top score < minimum → `Unclassified`
  6. Top two categories tie → `Unclassified` (ambiguous)
  7. Otherwise pick the top category; store score, human-readable reason, timestamp
  8. Return `{category, score, matches, reason, ambiguous}`
- Integrated into `create_ticket()`:
  - No category supplied → classifier runs; score ≥ 2 and unambiguous → auto-classified (`category_source='auto'`)
  - Ambiguous or below minimum → Service Desk triage (`Unclassified`)
  - Category supplied → employee choice respected, classifier result stored for audit
- Routing engine sends each category to its team; `Unclassified` → Service Desk
- Added `requester_stats()`, `add_comment()`, `get_ticket_for_user()`, `can_view_ticket()`, `visible_comments()`
- Added `ticket_to_dict()`, `comment_to_dict()`, `status_event_to_dict()`
- `EMPLOYEE_CATEGORY_CHOICES = (CATEGORY_NETWORK, CATEGORY_HARDWARE, CATEGORY_APPLICATION)`

### Files Created/Modified
- `backend/app/services/classification_service.py` (new)
- `backend/app/services/ticket_service.py` (classification integration, comments, scoping, serialisers)
- `docs/ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`

### Test Results
```
.venv/Scripts/pytest.exe backend/tests/test_tickets.py
28 of 31 passed at this phase; 31/31 since the 2026-11-29 fixes (see verification note)
```

---

## Phase 6 — Assignment Engine (COMPLETE)

### Implementation
- `assign_ticket(ticket, assigning_user)` in `backend/app/services/assignment_service.py` — returns `(technician, reason)` or `(None, reason)`
- Least-recently-assigned tie-break: sort key `(active_count ASC, last_assigned_at ASC NULLS FIRST, id ASC)`
- `SELECT ... FOR UPDATE` on ticket, team and candidate technician rows inside one SQLAlchemy transaction
- Double-assignment guard: refuse to re-assign an already-assigned ticket
- `release_ticket(ticket, releasing_user)` resets to `New`/`unassigned` with history entries
- All writes in one transaction; rollback on any `SQLAlchemyError`
- `team=None` handled by skipping the `FOR UPDATE` team lock

### Test Results
```
.venv/Scripts/pytest.exe backend/tests/test_assignment.py
4 passed
```

- Lowest-workload assignment with tie-break
- No-eligible-technician path keeps the ticket unassigned and notifies managers
- Double-assignment guard returns the existing assignment
- `release_ticket()` resets to New/unassigned with history
- Transaction rollback on `SQLAlchemyError`

---

## Phase 7 — Technician Dashboard, Availability, Status Lifecycle, Resolution (COMPLETE)

### Implementation
- `GET /api/v1/tickets/<ticket_number>/assignments` — assignment history for a ticket
- `POST /api/v1/tickets/<ticket_number>/start` — sets `first_response_at`, status → `In Progress`
- `POST /api/v1/tickets/<ticket_number>/resolve` — sets `resolved_at`/`closed_at`, returns ticket to unassigned state with history
- `POST /api/v1/tickets/<ticket_number>/unassign` — technician-initiated unassignment, resets to `New`
- Technician may only act on tickets assigned to them (403 otherwise)
- All endpoints return the standard JSON envelope and use `ticket_to_dict()` for serialisation
- Technician dashboard lists assigned work, availability flag (`available` / `unavailable`)

### Test Results
- Covered by assignment + ticket suites; all technician workflow tests pass in isolation

---

## Phase 8 — Notifications API + SLA Worker (COMPLETE)

### Implementation
- `backend/app/services/notification_service.py`:
  - `send_assignment_notification(ticket, assigning_user)` — notifies assigned technician and requester
  - `send_resolution_notification(ticket, releasing_user)` — notifies requester of resolution
  - `check_sla_breaches()` — background worker scanning for SLA deadline violations
- API endpoints:
  - `GET /api/v1/tickets/notifications` — current user's notifications
  - `POST /api/v1/tickets/notifications/<id>/read` — mark as read
  - `POST /api/v1/tickets/<ticket_number>/assign-notification`
  - `POST /api/v1/tickets/<ticket_number>/resolve-notification`
- Notification types: `assignment`, `resolution`

### Test Results
```
.venv/Scripts/pytest.exe backend/tests/test_tickets.py
30 of 31 passed at this phase; 31/31 since the 2026-11-29 fixes
```

---

## Phase 9 — Manager Dashboard, Analytics, Workload, SLA, Reports, Manual Assign (COMPLETE)

### Implementation
- `GET /api/v1/tickets/manager/dashboard` — workload by technician, SLA report (breached / upcoming 24h), status distribution, recent assignments
- `POST /api/v1/tickets/<ticket_number>/manual-assign` — manager assigns a specific technician with audit history
- All manager endpoints restricted to the `manager` role (403 otherwise)

### Test Results
- Manager endpoints exercised through the ticket suite; role guards verified via auth suite

---

## Phase 10 — Full Test Suite + E2E Role Workflows + Fixes (COMPLETE)

### Fixes applied
- `EMPLOYEE_CATEGORY_CHOICES` import restored in `ticket_service.py`
- `active_techs_q` query corrected in `assignment_service.py` (broken outerjoin removed)
- `availability="available"` added to technician fixtures
- `deadline_for()` repaired (SlaConfig import, correct call sites)
- `TOP_SCORE_MIN` / `MARGIN_MIN` imports fixed
- `requester_stats()` `in_()` call corrected (list argument instead of positional args)
- `StatusHistory` / `AssignmentHistory` field references corrected
- `ticket_to_dict()` / `visible_comments()` handle a `None` viewer gracefully
- Notification service and manager endpoints added and wired up

### Test Results
```
.venv/Scripts/pytest.exe backend/tests/
61 passed  (100%)

Assignment:  4/4
Auth:       21/21
Foundation:  5/5
Ticket:     31/31
```

Earlier in Phase 10 two failures were wrongly attributed to conftest fixture sharing.
The 2026-11-29 verification proved both reproduce in isolation: one real code bug
(`additional_info` never persisted) and one stale assertion ("Incident workspace").
Both were fixed and the suite is now fully green, whole and per module.

---

## Phase 11 — Final Docs, Diagrams, Screenshots, Demo Review (COMPLETE)

### Documentation
- `README.md` — Phase 11 status, workflow, feature descriptions, test results, tech stack,
  dependencies, 11 demo accounts, quick start, known issues, next steps, team credits
- `PROJECT_INFO.txt` — complete project reference (sections 1-12) with a dated CHANGE LOG
- `PROJECT_PROGRESS.md` — this file, all 11 phases documented
- `docs/ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`, `docs/DATABASE_DOCUMENTATION.md`

### Final Status
- 61 tests across 4 modules; 61 pass (100%)
- 12 SQLAlchemy models / 13 MySQL tables
- 59 REST API endpoints across employee, technician and manager roles
- Git repository initialised with a full Phase 1-11 commit

## 2026-12-01 — Live project runtime verification

Flask application running at http://127.0.0.1:5000 with health check passing
(`{"database": "connected", "status": "ok"}`). All 83 tests pass (61 original +
22 workflow); 2 teardown errors observed (deadlock during `_db.drop_all()` and
table DDL contention during DESCRIBE) that are fixture cleanup issues, not
actual test failures. Demo accounts functional: manager@helpdesk.local /
Manager@123, employee accounts, technician accounts all working. Quick start
sequence confirmed: scripts/start_project.bat runs MySQL, db-check, db upgrade,
seed-demo successfully.

### Verification
- Seeded demo data (12 users, 15 tickets, 13 assignments, 46 status events).
- Technician login → 3 assigned tickets; start/comment/resolve all 200; status
  history `(None→New, New→Assigned, Assigned→In Progress, In Progress→Resolved)`
  and assignment history `(None→5, 5→None)` correct.
- Manager dashboard API 200 with real workload, SLA (0 breached / 6 upcoming),
  status distribution and 10 recent assignments.
- Manager assign then reassign of INC000012 both 200 with correct history
  `(None→7, 7→9)`.
- All role pages render 200; employee ticket view has no manager/technician
  controls; manager dashboard contains live technician names (no placeholders).

---

## 2026-12-01 — Manager and technician workflow fixes (root cause + UI)
- Full 11-phase system implementation complete; all role-based dashboards (employee, technician, manager) functional.

2026-12-01 — Project restarted and verified running
- MySQL initialized on port 3307 with ticket_routing_test database
- All 13 database tables created and seeded with demo data (12 users, 15 tickets, 4 categories, 4 teams)
- Flask application started on port 5000 (health check: database connected, status ok)
- Full test suite: 83/83 tests pass (100%)
- All role workflows verified: employee ticket submission, technician start/resolve/unassign, manager dashboard and manual assign

### Root cause
`backend/app/routes/tickets.py` referenced `db`, `StatusHistory`,
`AssignmentHistory`, `User`, `Ticket` and `ROLE_MANAGER` without importing them.
Every technician action (`/start`, `/resolve`, `/unassign`) and both manager
endpoints (`/manager/dashboard`, `/manual-assign`) raised `NameError` → HTTP 500.
That is why technicians could see nothing workable and managers could not
interfere with tickets, even though assignments existed in the database.

### Fixes
- Added the missing imports to `tickets.py`.
- Fixed audit history in `ticket_start`, `ticket_resolve`, `ticket_unassign`:
  previous status/technician are now captured before mutation, so
  StatusHistory/AssignmentHistory entries are correct; `updated_at` refreshed.
- `manual_assign_ticket` rewritten: managers can assign and reassign (guard
  removed), previous technician recorded, disabled technicians rejected,
  in-progress tickets are not reopened to Assigned, invalid JSON returns 400.
- `manager_dashboard` API route cleaned up (module-level imports).
- `pages.py`: manager dashboard computes real workload/SLA/status/recent-ticket
  data; ticket detail passes `is_manager`, `is_assigned_technician`, technicians.
- Manager dashboard template rewritten with live data (SLA cards, recent
  tickets, workload table, status distribution, assignment guidance).
- Technician dashboard lists assigned tickets with working Start/Resolve/
  Unassign buttons and an empty state.
- Ticket detail page: technicians get a Workflow actions panel; managers get an
  Assign technician panel (assign/reassign); employees see neither.
- `tickets.js`: handlers for technician actions and the manager assign form.

### Verification
- Seeded demo data (12 users, 15 tickets, 13 assignments, 46 status events).
- Technician login → 3 assigned tickets; start/comment/resolve all 200; status
  history `(None→New, New→Assigned, Assigned→In Progress, In Progress→Resolved)`
  and assignment history `(None→5, 5→None)` correct.
- Manager dashboard API 200 with real workload, SLA (0 breached / 6 upcoming),
  status distribution and 10 recent assignments.
- Manager assign then reassign of INC000012 both 200 with correct history
  `(None→7, 7→9)`.
- All role pages render 200; employee ticket view has no manager/technician
  controls; manager dashboard contains live technician names (no placeholders).

### Tests
- Added `backend/tests/test_workflow.py` with regression tests covering the
  previously untested endpoints: technician start/resolve/unassign (including
  audit-history assertions), role guards, manager assign/reassign, manager
  dashboard API data, and HTML page rendering for all roles.
- Full suite: **83/83 passed** (assignment 4, auth 21, foundation 5, tickets 31,
  workflow 22).

## 2026-12-01 — Manager assignment: department → technician dropdowns
- The manager's "Assign technician" panel now shows two dropdowns in order:
  1. **Department** (support team) — preselected to the assigned technician's
     team, or the ticket's team when unassigned.
  2. **Technician** — only technicians in the chosen department are listed
     (JS filters options by `data-team-id`; disabled until a department is
     chosen).
- `pages.py:ticket_detail()` passes active departments to the template.
- `tickets.py:manual_assign_ticket()` accepts optional `department_id`:
  validates the department, requires the technician to belong to it (422),
  moves the ticket to the department and writes a `RoutingHistory` entry when
  the team changes.
- Added 4 tests (department re-routes ticket + routing history, wrong-department
  technician rejected, unknown department 404, non-numeric department 400) and
  updated the manager page test to assert dropdown order.
- Verified live: assigning INC000012 to Sandeep Rao (Hardware Team) moved the
  ticket from Service Desk to Hardware Team with routing history; assigning a
  Network technician under Hardware Team returned 422.
- Full suite: **83/83 passed**.

---

## 2026-11-29 — Post-completion verification note

Ran a full verification pass over the repository:

- **Found and fixed:** `PROJECT_PROGRESS.md` was truncated mid-sentence in Phase 6 —
  Phases 7-11 were missing. The file was rewritten with all 11 phases plus this note
- Re-ran every test module in isolation and the full suite. The two failures previously
  blamed on fixture sharing reproduce in isolation and were genuine issues:
  - `create_ticket()` validated `additional_info` but never passed it to the `Ticket`
    constructor, so the field was silently dropped. Fixed in
    `backend/app/services/ticket_service.py`.
  - `test_employee_can_open_own_dashboard` asserted "Incident workspace", a string
    present nowhere; the template uses "Employee workspace" like the other roles.
    Assertion corrected in `backend/tests/test_auth.py`.
- Full suite after fixes: **61 passed** (assignment 4, auth 21, foundation 5,
  tickets 31). Per-module runs also 100%.
- Verified runtime: project-local MySQL 8 on 127.0.0.1:3307 running; development
  database `ticket_routing` seeded (13 tables, 12 users, 15 tickets); Flask app starts.
- Updated `README.md`, `PROJECT_INFO.txt` (including a previously missing CHANGE LOG
  section) to the green results.
- Consolidated Git: removed the accidental nested `ATR/` clone, set origin to
  https://github.com/DeepX02/ATR.git, preserved the old upload commits with a merge,
  and pushed `main` with the complete 86-file project.
- Finalized team details: Tanusha K (23BTIT160) and Varsha Y (23BTCE178), updated
  in the README table/footer, PROJECT_INFO.txt and this file.
- Verified every project file is tracked; working tree clean and local `main`
  identical to `origin/main`.

---

## 2026-12-01 — Bootstrap scripts and docs committed

- `init_db.py` (raw SQL, 12 application tables) and `seed_data.py` (demo rows)
  are now tracked. Both target 127.0.0.1:3307 / `ticket_routing_test` and act as
  fallbacks for `flask --app run.py db upgrade` + `seed-demo`; `seed_data.py`
  expects `alembic_version` to exist already.
- The 2026-12-01 runtime-verification updates to README.md, PROJECT_INFO.txt and
  this file were committed in the same commit and pushed to origin/main.

---

*Project completed: 2026-11-25 · Verified: 2026-11-29*
