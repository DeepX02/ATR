"""Technician and manager workflow regression tests.

Covers the endpoints that previously crashed with NameError because
`db`, `StatusHistory`, `AssignmentHistory`, `User`, `Ticket` and
`ROLE_MANAGER` were not imported in `backend/app/routes/tickets.py`.
"""

from datetime import timedelta

import pytest

from backend.app.extensions import db
from backend.app.models import (
    AssignmentHistory,
    Category,
    RoutingHistory,
    RoutingRule,
    SlaConfig,
    StatusHistory,
    Team,
    Ticket,
    User,
)
from backend.app.utils.time import utcnow


@pytest.fixture()
def workflow(app):
    """Teams, categories, one manager, one technician and two tickets."""
    teams = {
        name: Team(name=name, description=f"{name} support")
        for name in ("Network Team", "Hardware Team", "Application Support Team", "Service Desk")
    }
    categories = {
        name: Category(name=name, description=f"{name} category")
        for name in ("Network", "Hardware", "Application", "Unclassified")
    }
    db.session.add_all([*teams.values(), *categories.values()])
    db.session.flush()

    for category_name, team_key in {
        "Network": "Network Team",
        "Hardware": "Hardware Team",
        "Application": "Application Support Team",
        "Unclassified": "Service Desk",
    }.items():
        db.session.add(
            RoutingRule(
                category=categories[category_name],
                team=teams[team_key],
                is_active=True,
            )
        )

    for priority, response_hours, resolution_hours in (
        ("Critical", 1, 4),
        ("High", 2, 8),
        ("Medium", 4, 24),
        ("Low", 8, 72),
    ):
        db.session.add(
            SlaConfig(
                priority=priority,
                response_hours=response_hours,
                resolution_hours=resolution_hours,
            )
        )

    def make_user(name, email, role, team=None, availability="available"):
        user = User(
            name=name,
            email=email,
            role=role,
            team=team,
            availability=availability,
            password_hash="not-used-in-these-tests",
        )
        db.session.add(user)
        return user

    users = {
        "employee": make_user("Evan Employee", "evan@test.local", "employee"),
        "technician": make_user(
            "Tara Technician", "tara@test.local", "technician", teams["Network Team"]
        ),
        "other_technician": make_user(
            "Omar Technician", "omar@test.local", "technician", teams["Hardware Team"]
        ),
        "manager": make_user("Mia Manager", "mia@test.local", "manager", teams["Service Desk"]),
    }
    db.session.flush()

    now = utcnow()

    def make_ticket(number, status, technician, first_response=None):
        ticket = Ticket(
            ticket_number=number,
            requester=users["employee"],
            short_description=f"Ticket {number} subject",
            detailed_description=f"Detailed description for {number}.",
            category=categories["Network"],
            category_source="auto",
            classification_score=4,
            classification_reason="Matched network keywords.",
            classified_at=now,
            priority="High",
            status=status,
            team=teams["Network Team"],
            assigned_technician=technician,
            assignment_state="assigned" if technician else "unassigned",
            sla_deadline=now + timedelta(hours=8),
            first_response_at=first_response,
            created_at=now,
            updated_at=now,
        )
        db.session.add(ticket)
        db.session.flush()
        db.session.add(
            StatusHistory(
                ticket=ticket,
                previous_status=None,
                new_status="New",
                changed_by=users["employee"].id,
            )
        )
        if technician is not None:
            db.session.add(
                StatusHistory(
                    ticket=ticket,
                    previous_status="New",
                    new_status="Assigned",
                    changed_by=None,
                )
            )
            db.session.add(
                AssignmentHistory(
                    ticket=ticket,
                    previous_technician_id=None,
                    new_technician_id=technician.id,
                    assigned_by_user_id=None,
                    assignment_reason="Automatic assignment.",
                )
            )
        return ticket

    tickets = {
        "assigned": make_ticket("INC000001", "Assigned", users["technician"]),
        "in_progress": make_ticket(
            "INC000002", "In Progress", users["technician"], first_response=now
        ),
        "unassigned": make_ticket("INC000003", "New", None),
    }
    db.session.commit()

    return {"teams": teams, "categories": categories, "users": users, "tickets": tickets}


def act_as(client, user):
    with client.session_transaction() as session:
        session["user_id"] = user.id
        session.permanent = True


# ------------------------------------------------------------- technician API


def test_technician_can_start_assigned_ticket(client, workflow):
    tech = workflow["users"]["technician"]
    act_as(client, tech)

    response = client.post("/api/v1/tickets/INC000001/start")

    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["data"]["ticket"]["status"] == "In Progress"
    assert body["data"]["ticket"]["first_response_at"] is not None

    ticket = Ticket.query.filter_by(ticket_number="INC000001").one()
    assert ticket.status == "In Progress"
    assert ticket.first_response_at is not None
    # Regression: previous_status must be the real previous value, not the new one.
    last = ticket.status_history[-1]
    assert last.previous_status == "Assigned"
    assert last.new_status == "In Progress"


def test_technician_can_resolve_assigned_ticket(client, workflow):
    tech = workflow["users"]["technician"]
    act_as(client, tech)

    response = client.post("/api/v1/tickets/INC000002/resolve")

    assert response.status_code == 200
    assert response.get_json()["data"]["ticket"]["status"] == "Resolved"

    ticket = Ticket.query.filter_by(ticket_number="INC000002").one()
    assert ticket.status == "Resolved"
    assert ticket.assigned_technician_id is None
    assert ticket.assignment_state == "unassigned"
    # Regression: previous technician must be recorded before clearing.
    last_assignment = ticket.assignment_history[-1]
    assert last_assignment.previous_technician_id == tech.id
    assert last_assignment.new_technician_id is None
    last_status = ticket.status_history[-1]
    assert last_status.previous_status == "In Progress"
    assert last_status.new_status == "Resolved"


def test_technician_can_unassign_assigned_ticket(client, workflow):
    tech = workflow["users"]["technician"]
    act_as(client, tech)

    response = client.post("/api/v1/tickets/INC000002/unassign")

    assert response.status_code == 200
    assert response.get_json()["data"]["ticket"]["status"] == "New"

    ticket = Ticket.query.filter_by(ticket_number="INC000002").one()
    assert ticket.status == "New"
    assert ticket.assigned_technician_id is None
    assert ticket.first_response_at is None
    last_assignment = ticket.assignment_history[-1]
    assert last_assignment.previous_technician_id == tech.id
    last_status = ticket.status_history[-1]
    assert last_status.previous_status == "In Progress"
    assert last_status.new_status == "New"


def test_technician_cannot_start_someone_elses_ticket(client, workflow):
    act_as(client, workflow["users"]["other_technician"])

    response = client.post("/api/v1/tickets/INC000001/start")

    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "forbidden"


def test_technician_cannot_resolve_someone_elses_ticket(client, workflow):
    act_as(client, workflow["users"]["other_technician"])

    response = client.post("/api/v1/tickets/INC000001/resolve")

    assert response.status_code == 403


# ---------------------------------------------------------------- manager API


def test_manager_can_manually_assign_unassigned_ticket(client, workflow):
    act_as(client, workflow["users"]["manager"])
    tech = workflow["users"]["other_technician"]

    response = client.post(
        "/api/v1/tickets/INC000003/manual-assign",
        json={"technician_id": tech.id},
    )

    assert response.status_code == 200
    ticket = Ticket.query.filter_by(ticket_number="INC000003").one()
    assert ticket.assigned_technician_id == tech.id
    assert ticket.status == "Assigned"
    last_assignment = ticket.assignment_history[-1]
    assert last_assignment.previous_technician_id is None
    assert last_assignment.new_technician_id == tech.id
    assert last_assignment.assigned_by_user_id == workflow["users"]["manager"].id


def test_manager_can_reassign_an_already_assigned_ticket(client, workflow):
    """Regression: the old double-assignment guard rejected this with 422."""
    act_as(client, workflow["users"]["manager"])
    tech = workflow["users"]["technician"]
    new_tech = workflow["users"]["other_technician"]

    response = client.post(
        "/api/v1/tickets/INC000001/manual-assign",
        json={"technician_id": new_tech.id},
    )

    assert response.status_code == 200
    ticket = Ticket.query.filter_by(ticket_number="INC000001").one()
    assert ticket.assigned_technician_id == new_tech.id
    last_assignment = ticket.assignment_history[-1]
    assert last_assignment.previous_technician_id == tech.id
    assert last_assignment.new_technician_id == new_tech.id


def test_manager_reassign_does_not_reopen_in_progress_ticket(client, workflow):
    act_as(client, workflow["users"]["manager"])
    new_tech = workflow["users"]["other_technician"]

    response = client.post(
        "/api/v1/tickets/INC000002/manual-assign",
        json={"technician_id": new_tech.id},
    )

    assert response.status_code == 200
    ticket = Ticket.query.filter_by(ticket_number="INC000002").one()
    assert ticket.assigned_technician_id == new_tech.id
    assert ticket.status == "In Progress"


def test_manager_manual_assign_rejects_unknown_technician(client, workflow):
    act_as(client, workflow["users"]["manager"])

    response = client.post(
        "/api/v1/tickets/INC000003/manual-assign",
        json={"technician_id": 999999},
    )

    assert response.status_code == 404


def test_manager_manual_assign_requires_technician_id(client, workflow):
    act_as(client, workflow["users"]["manager"])

    response = client.post("/api/v1/tickets/INC000003/manual-assign", json={})

    assert response.status_code == 400


def test_manager_assign_with_department_moves_ticket_and_audits_routing(
    client, workflow
):
    """Choosing a department and one of its technicians re-routes the ticket."""
    act_as(client, workflow["users"]["manager"])
    hardware_team = workflow["teams"]["Hardware Team"]
    hardware_tech = workflow["users"]["other_technician"]

    response = client.post(
        "/api/v1/tickets/INC000003/manual-assign",
        json={"technician_id": hardware_tech.id, "department_id": hardware_team.id},
    )

    assert response.status_code == 200
    ticket = Ticket.query.filter_by(ticket_number="INC000003").one()
    assert ticket.assigned_technician_id == hardware_tech.id
    assert ticket.team_id == hardware_team.id

    routing = (
        RoutingHistory.query.filter_by(ticket_id=ticket.id)
        .order_by(RoutingHistory.id.desc())
        .first()
    )
    assert routing is not None
    assert routing.previous_team_id == workflow["teams"]["Network Team"].id
    assert routing.new_team_id == hardware_team.id
    assert routing.routed_by_user_id == workflow["users"]["manager"].id


def test_manager_assign_rejects_technician_outside_department(client, workflow):
    """The second dropdown must only contain technicians from the department."""
    act_as(client, workflow["users"]["manager"])
    hardware_team = workflow["teams"]["Hardware Team"]
    network_tech = workflow["users"]["technician"]

    response = client.post(
        "/api/v1/tickets/INC000003/manual-assign",
        json={"technician_id": network_tech.id, "department_id": hardware_team.id},
    )

    assert response.status_code == 422
    assert response.get_json()["error"]["code"] == "validation_error"
    ticket = Ticket.query.filter_by(ticket_number="INC000003").one()
    assert ticket.assigned_technician_id is None


def test_manager_assign_rejects_unknown_department(client, workflow):
    act_as(client, workflow["users"]["manager"])
    tech = workflow["users"]["technician"]

    response = client.post(
        "/api/v1/tickets/INC000003/manual-assign",
        json={"technician_id": tech.id, "department_id": 999999},
    )

    assert response.status_code == 404


def test_manager_assign_rejects_non_numeric_department(client, workflow):
    act_as(client, workflow["users"]["manager"])
    tech = workflow["users"]["technician"]

    response = client.post(
        "/api/v1/tickets/INC000003/manual-assign",
        json={"technician_id": tech.id, "department_id": "hardware"},
    )

    assert response.status_code == 400


def test_non_manager_cannot_manually_assign(client, workflow):
    act_as(client, workflow["users"]["technician"])
    tech = workflow["users"]["other_technician"]

    response = client.post(
        "/api/v1/tickets/INC000003/manual-assign",
        json={"technician_id": tech.id},
    )

    assert response.status_code == 403


def test_manager_dashboard_api_returns_live_data(client, workflow):
    act_as(client, workflow["users"]["manager"])

    response = client.get("/api/v1/tickets/manager/dashboard")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert "workload_by_technician" in data
    assert "sla_report" in data
    assert "status_distribution" in data
    assert "recent_assignments" in data
    workload_names = {row["technician_name"] for row in data["workload_by_technician"]}
    assert "Tara Technician" in workload_names


def test_non_manager_cannot_open_manager_dashboard_api(client, workflow):
    act_as(client, workflow["users"]["technician"])

    response = client.get("/api/v1/tickets/manager/dashboard")

    assert response.status_code == 403


# ---------------------------------------------------------------- HTML pages


def test_technician_dashboard_lists_assigned_tickets(client, workflow):
    act_as(client, workflow["users"]["technician"])

    response = client.get("/technician")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "INC000001" in html
    assert "data-tech-action" in html
    assert "Assignment queue" in html


def test_manager_dashboard_renders_live_technician_data(client, workflow):
    act_as(client, workflow["users"]["manager"])

    response = client.get("/manager")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Technician workload" in html
    assert "Tara Technician" in html
    assert "SLA breached" in html
    assert "Status distribution" in html


def test_manager_ticket_page_has_department_then_technician_dropdowns(
    client, workflow
):
    act_as(client, workflow["users"]["manager"])

    response = client.get("/tickets/INC000001")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "manual-assign-form" in html
    # Department dropdown appears before the technician dropdown.
    assert 'id="department-id"' in html
    assert 'id="technician-id"' in html
    assert html.index('id="department-id"') < html.index('id="technician-id"')
    # Both departments and technicians are listed, and options carry team IDs
    # so the frontend can filter the technician list.
    assert "Network Team" in html
    assert "Hardware Team" in html
    assert "Omar Technician" in html
    assert "data-team-id=" in html


def test_technician_ticket_page_has_workflow_panel(client, workflow):
    act_as(client, workflow["users"]["technician"])

    response = client.get("/tickets/INC000001")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Workflow actions" in html
    assert "data-ticket-action" in html


def test_employee_ticket_page_hides_staff_controls(client, workflow):
    act_as(client, workflow["users"]["employee"])

    response = client.get("/tickets/INC000001")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "manual-assign-form" not in html
    assert "Workflow actions" not in html
