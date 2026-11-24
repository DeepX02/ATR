# Database Documentation

**Database:** `ticket_routing` (MySQL 8.0, InnoDB, `utf8mb4_unicode_ci`)
**Test database:** `ticket_routing_test`
**Schema version:** `9d4608209cb0` (initial schema)

---

## 1. Setup Options

### Option A — migrations (recommended)

```bash
cd automated-ticket-routing
.venv\Scripts\activate
flask --app run.py db upgrade
flask --app run.py seed-demo
flask --app run.py db-check
```

### Option B — portable SQL scripts

Use this for a fresh database when you do not want to run Alembic.
`schema.sql` creates all tables **including** `alembic_version`; `seed.sql`
inserts the demo data and the current migration revision, so both setup paths
end in the same state.

```bash
mysql -h 127.0.0.1 -P 3306 -u ticket_app -p ticket_routing < database/schema.sql
mysql -h 127.0.0.1 -P 3306 -u ticket_app -p ticket_routing < database/seed.sql
```

Do not run `db upgrade` after Option B on the same database.

### Creating the database user

```sql
CREATE DATABASE ticket_routing CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE ticket_routing_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'ticket_app'@'127.0.0.1' IDENTIFIED BY 'choose-a-local-password';
GRANT ALL PRIVILEGES ON ticket_routing.* TO 'ticket_app'@'127.0.0.1';
GRANT ALL PRIVILEGES ON ticket_routing_test.* TO 'ticket_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

Then set `DB_HOST/DB_PORT/DB_USER/DB_PASSWORD` in `.env`.

---

## 2. Project-Local Development Instance (port 3307)

The machine's `MySQL80` service on port 3306 has an unknown `root` password, so
this project runs its own MySQL 8 instance from the MySQL binaries already
installed. The main service is **not modified**.

| Item | Value |
|---|---|
| Host / port | `127.0.0.1:3307` |
| Data directory | `.devmysql/data/` (git-ignored) |
| Root password inside this instance | none (local development only) |
| App user | `ticket_app` / `TicketAppDev#2026` (in `.env`) |
| Databases | `ticket_routing`, `ticket_routing_test` |

Commands:

```bat
scripts\init_dev_mysql.bat     :: once, if .devmysql\data does not exist
scripts\start_dev_mysql.bat    :: start on port 3307
scripts\stop_dev_mysql.bat     :: graceful shutdown
```

If you prefer the main MySQL service on 3306, create the databases/user there
and change `DB_PORT=3306` and `DB_PASSWORD` in `.env`.

---

## 3. Tables

| Table | Purpose | Key columns |
|---|---|---|
| `teams` | Support teams | `name` UNIQUE |
| `users` | Employees, technicians, managers | `email` UNIQUE, `role`, `team_id`, `availability`, `last_assigned_at` |
| `categories` | Classifiable categories | `name` UNIQUE |
| `tickets` | Incidents + current state | `ticket_number` UNIQUE, `status`, `priority`, `team_id`, `assigned_technician_id`, `sla_deadline` |
| `routing_rules` | Category → team mapping | `category_id` UNIQUE, `team_id` |
| `routing_history` | Every routing decision | `ticket_id`, `previous_team_id`, `new_team_id`, `reason` |
| `assignment_history` | Every technician assignment | `ticket_id`, `previous_technician_id`, `new_technician_id`, `assignment_reason` |
| `ticket_comments` | Public replies / internal notes | `ticket_id`, `user_id`, `is_internal` |
| `status_history` | Status transition audit | `previous_status`, `new_status`, `changed_by` |
| `priority_history` | Priority change audit | `previous_priority`, `new_priority`, `changed_by` |
| `notifications` | In-app notifications | `recipient_id`, `ticket_id`, `is_read` |
| `sla_config` | Per-priority targets | `priority` UNIQUE, `response_hours`, `resolution_hours` |
| `alembic_version` | Migration bookkeeping | `version_num` |

### Relationships

```
teams 1─* users, tickets, routing_rules
categories 1─* tickets, 1─1 routing_rules
users 1─* requested tickets, assigned tickets, notifications, comments
tickets 1─* routing_history, assignment_history, comments,
             status_history, priority_history, notifications
```

`tickets.assigned_technician_id` is the single source of truth for the current
assignment; `assignment_history` keeps the audit trail.

---

## 4. Indexes and Constraints

- PKs on every table; FKs with `RESTRICT`, `SET NULL` or `CASCADE` as appropriate.
- Unique: `users.email`, `teams.name`, `categories.name`, `tickets.ticket_number`,
  `routing_rules.category_id`, `sla_config.priority`.
- Composite indexes: `tickets(status, priority)`, `tickets(team_id, status)`,
  `tickets(assigned_technician_id, status)`,
  `users(role, team_id, availability)`,
  `notifications(recipient_id, is_read, created_at)`.

## 5. Data Conventions

- All datetimes are **naive UTC** (`DATETIME`), converted for display on the client.
- Ticket numbers are `INC` + zero-padded auto-increment id (`INC000001`). The row is
  inserted with a temporary unique value inside the transaction, then given its final
  number immediately after `flush()`.
- Statuses: `New`, `Assigned`, `In Progress`, `Pending`, `Resolved`, `Closed`.
- Priorities: `Critical`, `High`, `Medium`, `Low`.
- Active workload counts only `Assigned`, `In Progress`, `Pending`.

---

## 6. Demo Data

Seeded by `flask --app run.py seed-demo` (idempotent) or `database/seed.sql`.

- 4 teams, 12 users (1 manager, 3 employees, 8 technicians), 15 tickets,
  13 assignment records, 18 notifications.
- One technician (`divya@helpdesk.local`) is intentionally **unavailable** while
  still holding an assigned ticket — useful for demonstrating manual reassignment.
- Two Unclassified tickets wait in the Service Desk triage queue.
- Two resolved tickets deliberately breached their SLA, so manager SLA views have data.

### Development-only accounts

| Role | Email | Password |
|---|---|---|
| Manager | `manager@helpdesk.local` | `Manager@123` |
| Employee | `rahul@helpdesk.local` | `Employee@123` |
| Employee | `sneha@helpdesk.local` | `Employee@123` |
| Employee | `arjun@helpdesk.local` | `Employee@123` |
| Technician (Network) | `karthik@helpdesk.local` | `Technician@123` |
| Technician (Network) | `divya@helpdesk.local` | `Technician@123` |
| Technician (Hardware) | `sandeep@helpdesk.local` | `Technician@123` |
| Technician (Hardware) | `nisha@helpdesk.local` | `Technician@123` |
| Technician (Application) | `vikram@helpdesk.local` | `Technician@123` |
| Technician (Application) | `pooja@helpdesk.local` | `Technician@123` |
| Technician (Service Desk) | `amit@helpdesk.local` | `Technician@123` |
| Technician (Service Desk) | `ritu@helpdesk.local` | `Technician@123` |

These credentials are for local demonstration only.

---

## 7. Verification Queries

```sql
SELECT status, COUNT(*) FROM tickets GROUP BY status;
SELECT priority, COUNT(*) FROM tickets GROUP BY priority;
SELECT c.name, COUNT(*) FROM tickets t JOIN categories c ON c.id = t.category_id
GROUP BY c.name;
SELECT u.name, COUNT(*) AS active
FROM users u JOIN tickets t ON t.assigned_technician_id = u.id
WHERE t.status IN ('Assigned','In Progress','Pending')
GROUP BY u.id ORDER BY active DESC;
SELECT ticket_number, priority, sla_deadline, status FROM tickets ORDER BY id;
```

## 8. Reset

```sql
DROP DATABASE ticket_routing;
CREATE DATABASE ticket_routing CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Then run `flask --app run.py db upgrade && flask --app run.py seed-demo`.
