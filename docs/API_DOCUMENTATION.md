# API Documentation

**Status:** Phase 4 complete — authentication and employee ticket endpoints are implemented.
Technician, manager, notification and SLA endpoints are planned (Phases 6–9) and are **not**
available yet.

Base path: `/api/v1`
Content type: `application/json`
Authentication: Flask session cookie (`session`), set by `POST /api/v1/auth/login`
CSRF: every `POST`, `PATCH` and `DELETE` requires the `X-CSRFToken` header. The token is
rendered into the page as `<meta name="csrf-token" content="...">`.

---

## 1. Response envelope

Success:

```json
{
  "success": true,
  "data": { }
}
```

Error:

```json
{
  "success": false,
  "error": {
    "code": "invalid_credentials",
    "message": "Invalid email or password.",
    "fields": { "email": "Email is required." }
  }
}
```

`fields` is present only for validation errors.

---

## 2. Authentication (implemented)

### POST `/api/v1/auth/login`

Request:

```json
{
  "email": "manager@helpdesk.local",
  "password": "Manager@123"
}
```

Success `200`:

```json
{
  "success": true,
  "data": {
    "user": {
      "id": 1,
      "name": "Ananya Rao",
      "email": "manager@helpdesk.local",
      "role": "manager",
      "availability": "available",
      "is_active": true,
      "team": { "id": 4, "name": "Service Desk" }
    },
    "redirect": "/manager"
  }
}
```

Errors:

| Status | Code | Meaning |
|---|---|---|
| 400 | `csrf_error` | Missing or invalid CSRF token |
| 400 | `invalid_request` | Body is not a JSON object |
| 401 | `invalid_credentials` | Unknown email or wrong password |
| 403 | `account_disabled` | Account exists but is disabled |
| 422 | `validation_error` | Missing email/password; `fields` explains each |

The response never contains the password hash. Unknown email and wrong password return the
same message to prevent account enumeration.

### POST `/api/v1/auth/logout`

Clears the session. CSRF header required.

```json
{ "success": true, "data": { "message": "Signed out." } }
```

### GET `/api/v1/auth/me`

Returns the signed-in user. Requires a valid session.

```json
{ "success": true, "data": { "user": { "id": 2, "name": "Rahul Verma", "role": "employee", "...": "..." } } }
```

Unauthenticated response: `401` with code `unauthorized`.

---

## 3. HTML pages (implemented)

| Path | Access | Purpose |
|---|---|---|
| `/login` | public | Login screen |
| `/` | any | Redirects to `/login` or the role dashboard |
| `/employee` | employee | Employee workspace shell |
| `/technician` | technician | Technician workspace shell |
| `/manager` | manager | Manager workspace shell |
| `/healthz` | public | JSON health check incl. DB ping |

Wrong role → `403` page. No session → redirect to `/login`.

---

## 4. Planned endpoints (not implemented)

These are documented for planning only. They will be added and tested phase by phase.

| Method | Path | Role | Phase |
|---|---|---|---|
| GET/POST | `/api/v1/tickets` | employee / manager | 4 |
| GET | `/api/v1/tickets/<number>` | owner / technician / manager | 4 |
| POST | `/api/v1/tickets/<number>/comments` | owner / technician / manager | 4 |
| POST | `/api/v1/tickets/<number>/classify` | manager | 5 |
| POST | `/api/v1/tickets/<number>/assign` | manager | 6 |
| POST | `/api/v1/tickets/<number>/reassign` | manager | 6 |
| GET | `/api/v1/technician/tickets` | technician | 7 |
| PATCH | `/api/v1/technician/availability` | technician | 7 |
| POST | `/api/v1/tickets/<number>/status` | technician / manager | 7 |
| POST | `/api/v1/tickets/<number>/resolve` | technician / manager | 7 |
| GET | `/api/v1/notifications` | any | 8 |
| GET | `/api/v1/notifications/unread-count` | any | 8 |
| POST | `/api/v1/notifications/<id>/read` | any | 8 |
| POST | `/api/v1/notifications/read-all` | any | 8 |
| GET | `/api/v1/manager/stats` | manager | 9 |
| GET | `/api/v1/manager/analytics` | manager | 9 |
| GET | `/api/v1/manager/workload` | manager | 9 |
| GET | `/api/v1/manager/sla` | manager | 9 |
| GET | `/api/v1/manager/reports` | manager | 9 |

Planned conventions: `page` / `per_page` query parameters (max 100), `meta` object with
pagination details, and the same response envelope.

---

## 5. Error codes used so far

| Code | Status | Meaning |
|---|---|---|
| `csrf_error` | 400 | CSRF token missing/invalid |
| `invalid_request` | 400 | Malformed request body |
| `unauthorized` | 401 | No valid session |
| `invalid_credentials` | 401 | Login failed |
| `account_disabled` | 403 | Account disabled |
| `forbidden` | 403 | Authenticated but wrong role |
| `not_found` | 404 | Unknown API path |
| `validation_error` | 422 | Field validation failed |
| `server_error` | 500 | Unhandled server error (details logged only) |
