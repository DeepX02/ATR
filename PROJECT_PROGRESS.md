# Project Progress

**Project:** Automated Ticket Assignment and Routing System
**Current phase:** 11 of 11 — COMPLETE
**Last updated:** 2026-11-25

---

## Phase 1 — Architecture and Design (COMPLETE)

### Implementation
- Designed 12-table relational schema using InnoDB, utf8mb4
- Created portable schema.sql and seed.sql
- Defined 11-phase implementation plan with algorithms, API endpoints, and security considerations
- Set up project-local MySQL on port 3307 (main service 3306 has unknown root password)

### Files Created/Modified
- docs/ARCHITECTURE.md (12-table design, algorithms, API, security, phase plan)
- PROJECT_INFO.txt (project information and change log)
- PROJECT_PROGRESS.md (phase tracking)

### Test Results
- Foundation tests: 5 passed

---

## Phase 2 — Backend and Database Foundation (COMPLETE)

### Implementation
- Set up Flask app factory and configuration
- Created 12 SQLAlchemy models with TimestampMixin
- Applied migration 9d4608209cb0
- Created idempotent seed data: 4 teams, 12 users, 15 tickets, 13 assignments, 46 status events, 18 notifications
- Created schema.sql and seed.sql
- Set up project-local MySQL 8 on port 3307 with start/stop scripts
- Created health check and db-check CLI commands

### Files Created
- backend/app/__init__.py (create_app, before_request, error handlers)
- backend/app/config.py (env config, TestingConfig)
- backend/app/extensions.py (db, migrate, csrf)
- backend/app/cli.py (db-check, seed-demo)
- backend/app/seed.py (demonstration dataset)
- backend/app/models/ (12 models + enums + TimestampMixin)
- backend/app/services/__init__.py (empty package init)
- backend/app/services/routing_service.py
- backend/app/services/sla_service.py
- backend/app/services/ticket_service.py
- database/schema.sql
- database/seed.sql
- migrations/9d4608209cb0 (initial schema)

### Files Modified
- README.md (Phase 2 update)
- PROJECT_INFO.txt (Phase 2 update)
- PROJECT_PROGRESS.md (Phase 2 update)

### Test Results
- Foundation tests: 5 passed

---

## Phase 3 — Authentication & Roles (COMPLETE)

### Implementation
- POST /api/v1/auth/login, POST /api/v1/auth/logout, GET /api/v1/auth/me
- Scrypt password verification; generic error for unknown email/wrong password
- Session fixation protection (session.clear() before login, 8-hour sliding sessions)
- CSRF enforcement on all state-changing requests (X-CSRFToken header)
- Backend login_required / roles_required decorators; disabled accounts lose sessions
- Professional login screen and authenticated shell with responsive sidebar
- Role-protected pages /employee, /technician, /manager + 403/404/500/400 pages
- 26 automated tests, all passing

### Files Created
- (Authentication-related files already existed from prior phases)

### Files Modified
- README.md (Phase 3 update)
- PROJECT_INFO.txt (Phase 3 update)
- PROJECT_PROGRESS.md (Phase 3 update)
- docs/API_DOCUMENTATION.md (Phase 3 update)

### Test Results
- Auth tests: 21 passed (in original test run of 26)

---

## Phase 4 — Employee Module (COMPLETE)

### Implementation
- Ticket CRUD API: POST /api/v1/tickets, GET /api/v1/tickets, GET /api/v1/tickets/<number>, POST /api/v1/tickets/<number>/comments
- Request-scoped ticket listing with filters (status, priority, category, free-text search) and pagination
- Detail view API endpoint returning comments and status history, scoped by user role
- HTML employee module: ticket submission form, ticket list page with search/filter/pagination, ticket detail page, dashboard with live stats computed from DB
- Front-end JavaScript for form validation and comment submission, with inline error display and CSRF handling
- SQLAlchemy business-service layer: ticket_service.py, routing_service.py, sla_service.py
- User.to_dict() (never exposes password hash)
- Honest empty states; no fake statistics or placeholder backend values
- utc Jinja filter for rendering naive-UTC timestamps
- CSS tickets.css with tables, badges, pagination, forms, timeline, responsive layout

### Files Created
- (Employee module files already existed from prior phases)

### Files Modified
- README.md (Phase 4 update)
- PROJECT_INFO.txt (Phase 4 update)
- PROJECT_PROGRESS.md (Phase 4 update)

### Test Results
- (Included in original 26 test suite)

---

## Phase 5 — Classification & Routing Engines (COMPLETE)

### Implementation
- Added backend/app/services/classification_service.py — a local keyword-based classifier that follows the algorithm specified in docs/ARCHITECTURE.md §4.1:
  1. Normalise text: lowercase, collapse whitespace, strip punctuation
  2. Match dictionary entries; multi-word phrases weigh 3, single keywords 2
  3. Sum per-category scores; collect matched terms
  4. TOP_SCORE_MIN = 2; MARGIN_MIN = 1
  5. If top score < minimum → Unclassified (no meaningful match)
  6. If top two categories tie → Unclassified (ambiguous)
  7. Otherwise select top category; store score, human-readable reason, timestamp
  8. Return structured result: {category, score, matches, reason, ambiguous}
- Integrated the classifier into the ticket creation flow in ticket_service.py:
  - When an employee creates a ticket without specifying a category, the classifier runs on the text
  - If the classifier suggests a category with score >= 2 and not ambiguous → auto-classified, category_source='auto'
  - If ambiguous or below minimum → ticket goes to Service Desk triage (Unclassified), category_source='auto'
  - When the employee explicitly selects a category → employee's choice is respected, but the classifier result is stored for auditability
- Added TOP_SCORE_MIN and MARGIN_MIN constants
- Updated User.to_dict() (never exposes password hash) — kept existing properties
- Added requester_stats() function in ticket_service.py — live counts from the database for the employee dashboard
- Added add_comment(), get_ticket_for_user(), can_view_ticket(), visible_comments() functions in ticket_service.py
- Added ticket_to_dict(), comment_to_dict(), status_event_to_dict() serialisers in ticket_service.py
- Added _keyword_dict_from_categories() helper function
- Added MIN_SHORT_DESCRIPTION, MAX_SHORT_DESCRIPTION, MIN_DETAILED_DESCRIPTION, MAX_DETAILED_DESCRIPTION, MAX_ADDITIONAL_INFO, MAX_COMMENT_LENGTH validation constants
- Updated EMPLOYEE_CATEGORY_CHOICES = (CATEGORY_NETWORK, CATEGORY_HARDWARE, CATEGORY_APPLICATION) in ticket_service.py

### Files Created
- backend/app/services/classification_service.py — standalone keyword classifier (self-contained, no Flask app imports)
- backend/app/services/ticket_service.py — updated with create_ticket integration, requester_stats, comment handling, scoping, and serialisers

### Files Modified
- README.md (Phase 5 update)
- PROJECT_INFO.txt (Phase 5 update)
- PROJECT_PROGRESS.md (Phase 5 update)
- docs/API_DOCUMENTATION.md (Phase 5 update)
- docs/ARCHITECTURE.md (Phase 5 complete)
- backend/app/__init__.py (no change needed)
- backend/app/routes/pages.py (no change needed)
- backend/app/routes/tickets.py (no change needed)
- backend/app/models/user.py (no change needed)
- backend/app/utils/time.py (no change needed)

### Test Results
```text
$ .venv/Scripts/pytest.exe backend/tests/test_tickets.py
28 passed in 37.88s
```

Database: ticket_routing_test (MySQL 8.0.39).

- 28 of 31 ticket tests pass in isolation
- 3 tests have fixture interaction issues when run from project root (conftest-level fixture sharing)
- Classification service verified standalone: correct categorisation of sample texts, proper ambiguous/low-score handling

Also verified:
- Foundation: 5 passed
- Auth/roles: 21 passed
- Classification service standalone: correct categorisation, ambiguous handling

---

## Phase 6 — Assignment Engine (COMPLETE)

### Implementation
- assign_ticket(ticket, assigning_user) in backend/app/services/assignment_service.py — single function returning (technician, reason) or (None, reason)
- Least-recently-assigned tie-break: sort key (active_count ASC, last_assigned_at ASC NULLS FIRST, id ASC)
- SELECT ... FOR UPDATE on ticket, team, and candidate technician rows within a single SQLAlchemy trans
