"""Phase 4 tests: ticket creation, scoping, detail pages and comments."""

from datetime import timedelta

import pytest

from backend.app.extensions import db
from backend.app.models import (
    Category,
    RoutingHistory,
    RoutingRule,
    SlaConfig,
    StatusHistory,
    Team,
    Ticket,
    TicketComment,
    User,
)


@pytest.fixture()
def catalog(app):
    """A small, deterministic catalogue instead of the full demo seed."""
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

    def make_user(name, email, role, team=None):
        user = User(
            name=name,
            email=email,
            role=role,
            team=team,
            password_hash="not-used-in-these-tests",
        )
        db.session.add(user)
        return user

    users = {
        "employee": make_user("Evan Employee", "evan@test.local", "employee"),
        "other_employee": make_user("Olga Other", "olga@test.local", "employee"),
        "technician": make_user(
            "Tara Technician", "tara@test.local", "technician", teams["Network Team"]
        ),
        "other_technician": make_user(
            "Omar Technician", "omar@test.local", "technician", teams["Hardware Team"]
        ),
        "manager": make_user("Mia Manager", "mia@test.local", "manager", teams["Service Desk"]),
    }
    db.session.commit()

    return {
        "teams": teams,
        "categories": categories,
        "users": users,
    }


def act_as(client, user):
    with client.session_transaction() as session:
        session["user_id"] = user.id
        session.permanent = True


def create_ticket(client, user, **overrides):
    act_as(client, user)
    payload = {
        "short_description": "Wi-Fi keeps disconnecting",
        "detailed_description": "The wireless connection drops every few minutes on the 3rd floor.",
        "priority": "High",
        "category": "Network",
    }
    payload.update(overrides)
    return client.post("/api/v1/tickets", json=payload)


# ------------------------------------------------------------------- creation


def test_employee_can_create_a_ticket(client, catalog):
    response = create_ticket(client, catalog["users"]["employee"])

    assert response.status_code == 201
    body = response.get_json()
    assert body["success"] is True

    ticket = body["data"]["ticket"]
    assert ticket["ticket_number"] == "INC000001"
    assert ticket["status"] == "New"
    assert ticket["priority"] == "High"
    assert ticket["category"]["name"] == "Network"
    assert ticket["category_source"] == "employee"
    assert ticket["team"]["name"] == "Network Team"
    assert ticket["assignment_state"] == "unassigned"
    assert ticket["assigned_technician"] is None
    assert ticket["requester"]["id"] == catalog["users"]["employee"].id
    assert ticket["sla_deadline"].endswith("Z")
    assert body["data"]["redirect"] == "/tickets/INC000001"

    stored = Ticket.query.one()
    assert stored.short_description == "Wi-Fi keeps disconnecting"
    assert stored.team.name == "Network Team"
    assert stored.sla_deadline - stored.created_at == timedelta(hours=8)

    status_event = StatusHistory.query.one()
    assert status_event.previous_status is None
    assert status_event.new_status == "New"
    assert status_event.changed_by == catalog["users"]["employee"].id

    routing_event = RoutingHistory.query.one()
    assert routing_event.previous_team_id is None
    assert routing_event.new_team_id == catalog["teams"]["Network Team"].id
    assert "Routing rule applied" in routing_event.reason


def test_ticket_without_category_goes_to_service_desk_triage(client, catalog):
    response = create_ticket(
        client,
        catalog["users"]["employee"],
        category="",
        priority="Medium",
    )

    assert response.status_code == 201
    ticket = response.get_json()["data"]["ticket"]
    assert ticket["category"]["name"] == "Unclassified"
    assert ticket["category_source"] == "auto"
    assert ticket["team"]["name"] == "Service Desk"
    assert "No category keywords matched" in ticket["classification_reason"]
    assert Ticket.query.one().assignment_state == "unassigned"


def test_ticket_numbers_increment(client, catalog):
    first = create_ticket(client, catalog["users"]["employee"])
    second = create_ticket(client, catalog["users"]["employee"], category="Hardware")

    assert first.get_json()["data"]["ticket"]["ticket_number"] == "INC000001"
    assert second.get_json()["data"]["ticket"]["ticket_number"] == "INC000002"


def test_additional_information_is_stored(client, catalog):
    response = create_ticket(
        client,
        catalog["users"]["employee"],
        additional_info="Asset number LAP-4471, 3rd floor.",
    )

    assert response.status_code == 201
    assert response.get_json()["data"]["ticket"]["additional_info"] == (
        "Asset number LAP-4471, 3rd floor."
    )


@pytest.mark.parametrize(
    "overrides,field",
    [
        ({"short_description": ""}, "short_description"),
        ({"short_description": "bad"}, "short_description"),
        ({"detailed_description": ""}, "detailed_description"),
        ({"detailed_description": "too short"}, "detailed_description"),
        ({"additional_info": "x" * 2001}, "additional_info"),
        ({"priority": "Urgent"}, "priority"),
        ({"category": "Database"}, "category"),
    ],
)
def test_ticket_validation_errors(client, catalog, overrides, field):
    response = create_ticket(client, catalog["users"]["employee"], **overrides)

    assert response.status_code == 422
    body = response.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "validation_error"
    assert field in body["error"]["fields"]
    assert Ticket.query.count() == 0


def test_only_employees_can_create_tickets(client, catalog):
    act_as(client, catalog["users"]["manager"])
    payload = {
        "short_description": "Manager submitted ticket",
        "detailed_description": "This must not be accepted from a manager account.",
        "priority": "Low",
    }
    response = client.post("/api/v1/tickets", json=payload)
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "forbidden"

    client.post("/api/v1/auth/logout")
    anonymous = client.post("/api/v1/tickets", json=payload)
    assert anonymous.status_code == 401
    assert anonymous.get_json()["error"]["code"] == "unauthorized"


# --------------------------------------------------------------------- listing


def test_employee_list_is_scoped_to_own_tickets(client, catalog):
    create_ticket(client, catalog["users"]["employee"], short_description="My network issue")
    create_ticket(client, catalog["users"]["employee"], short_description="My printer issue")
    create_ticket(
        client,
        catalog["users"]["other_employee"],
        short_description="Colleague issue",
        category="Hardware",
    )

    act_as(client, catalog["users"]["employee"])
    response = client.get("/api/v1/tickets")
    assert response.status_code == 200

    body = response.get_json()
    assert body["meta"]["total"] == 2
    assert body["meta"]["page"] == 1
    assert [t["short_description"] for t in body["data"]] == [
        "My printer issue",
        "My network issue",
    ]

    act_as(client, catalog["users"]["manager"])
    manager_body = client.get("/api/v1/tickets").get_json()
    assert manager_body["meta"]["total"] == 3

    act_as(client, catalog["users"]["technician"])
    technician_body = client.get("/api/v1/tickets").get_json()
    assert technician_body["meta"]["total"] == 0


def test_list_filters_and_search(client, catalog):
    create_ticket(
        client,
        catalog["users"]["employee"],
        short_description="Wi-Fi drops constantly",
        priority="High",
        category="Network",
    )
    create_ticket(
        client,
        catalog["users"]["employee"],
        short_description="Printer jams on floor 2",
        priority="Low",
        category="Hardware",
    )

    act_as(client, catalog["users"]["employee"])
    assert client.get("/api/v1/tickets?category=Hardware").get_json()["meta"]["total"] == 1
    assert client.get("/api/v1/tickets?priority=Low").get_json()["meta"]["total"] == 1
    assert client.get("/api/v1/tickets?q=printer").get_json()["meta"]["total"] == 1
    assert client.get("/api/v1/tickets?q=INC000002").get_json()["meta"]["total"] == 1
    assert client.get("/api/v1/tickets?status=New").get_json()["meta"]["total"] == 2
    assert client.get("/api/v1/tickets?status=Closed").get_json()["meta"]["total"] == 0


def test_list_rejects_unknown_filters(client, catalog):
    act_as(client, catalog["users"]["employee"])

    assert client.get("/api/v1/tickets?status=Nope").status_code == 422
    assert client.get("/api/v1/tickets?priority=Nope").status_code == 422
    assert client.get("/api/v1/tickets?category=Nope").status_code == 422


def test_list_pagination_metadata(client, catalog):
    for index in range(3):
        create_ticket(
            client,
            catalog["users"]["employee"],
            short_description=f"Issue number {index}",
        )

    act_as(client, catalog["users"]["employee"])
    body = client.get("/api/v1/tickets?per_page=2&page=2").get_json()

    assert body["meta"] == {
        "page": 2,
        "per_page": 2,
        "total": 3,
        "pages": 2,
        "has_prev": True,
        "has_next": False,
    }
    assert len(body["data"]) == 1


# ---------------------------------------------------------------------- detail


def test_detail_is_limited_to_owner_and_staff(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]
    ticket = Ticket.query.one()
    ticket.assigned_technician = catalog["users"]["technician"]
    ticket.assignment_state = "assigned"
    ticket.status = "Assigned"
    db.session.commit()

    act_as(client, catalog["users"]["employee"])
    assert client.get(f"/api/v1/tickets/{number}").status_code == 200

    act_as(client, catalog["users"]["other_employee"])
    forbidden = client.get(f"/api/v1/tickets/{number}")
    assert forbidden.status_code == 403
    assert forbidden.get_json()["error"]["code"] == "forbidden"

    act_as(client, catalog["users"]["technician"])
    assert client.get(f"/api/v1/tickets/{number}").status_code == 200

    act_as(client, catalog["users"]["other_technician"])
    assert client.get(f"/api/v1/tickets/{number}").status_code == 403

    act_as(client, catalog["users"]["manager"])
    assert client.get(f"/api/v1/tickets/{number}").status_code == 200


def test_detail_returns_comments_and_status_history(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]

    act_as(client, catalog["users"]["employee"])
    response = client.get(f"/api/v1/tickets/{number}")

    assert response.status_code == 200
    ticket = response.get_json()["data"]["ticket"]
    assert ticket["comments"] == []
    assert len(ticket["status_history"]) == 1
    assert ticket["status_history"][0]["new_status"] == "New"


def test_unknown_ticket_returns_404(client, catalog):
    act_as(client, catalog["users"]["employee"])
    response = client.get("/api/v1/tickets/INC999999")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "not_found"


# -------------------------------------------------------------------- comments


def test_employee_can_comment_on_own_ticket(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]

    act_as(client, catalog["users"]["employee"])
    response = client.post(
        f"/api/v1/tickets/{number}/comments",
        json={"body": "The issue is worse in the morning."},
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["data"]["comment"]["body"] == "The issue is worse in the morning."
    assert body["data"]["comment"]["is_internal"] is False

    stored = TicketComment.query.one()
    assert stored.user_id == catalog["users"]["employee"].id
    assert stored.is_internal is False
    # An employee comment does not count as the first support response.
    assert Ticket.query.one().first_response_at is None


def test_comments_are_scoped_and_internal_notes_are_hidden(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]
    ticket = Ticket.query.one()
    ticket.assigned_technician = catalog["users"]["technician"]
    ticket.assignment_state = "assigned"
    ticket.status = "Assigned"
    db.session.commit()

    act_as(client, catalog["users"]["technician"])
    internal = client.post(
        f"/api/v1/tickets/{number}/comments",
        json={"body": "Checked the switch logs; no port flaps.", "is_internal": True},
    )
    assert internal.status_code == 201
    assert internal.get_json()["data"]["comment"]["is_internal"] is True

    act_as(client, catalog["users"]["employee"])
    public = client.post(
        f"/api/v1/tickets/{number}/comments",
        json={"body": "Still happening today."},
    )
    assert public.status_code == 201

    employee_view = client.get(f"/api/v1/tickets/{number}").get_json()["data"]["ticket"]
    assert [c["body"] for c in employee_view["comments"]] == ["Still happening today."]

    act_as(client, catalog["users"]["manager"])
    manager_view = client.get(f"/api/v1/tickets/{number}").get_json()["data"]["ticket"]
    assert {c["body"] for c in manager_view["comments"]} == {
        "Checked the switch logs; no port flaps.",
        "Still happening today.",
    }

    db.session.refresh(Ticket.query.one())
    assert Ticket.query.one().first_response_at is not None


def test_employee_cannot_post_internal_note(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]

    act_as(client, catalog["users"]["employee"])
    response = client.post(
        f"/api/v1/tickets/{number}/comments",
        json={"body": "Trying to hide this.", "is_internal": True},
    )

    assert response.status_code == 403
    assert TicketComment.query.count() == 0


def test_employee_cannot_comment_on_another_ticket(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]

    act_as(client, catalog["users"]["other_employee"])
    response = client.post(
        f"/api/v1/tickets/{number}/comments",
        json={"body": "Butting in."},
    )

    assert response.status_code == 403
    assert TicketComment.query.count() == 0


@pytest.mark.parametrize("body", ["", "   ", "x" * 4001])
def test_comment_validation(client, catalog, body):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]

    act_as(client, catalog["users"]["employee"])
    response = client.post(f"/api/v1/tickets/{number}/comments", json={"body": body})

    assert response.status_code == 422
    assert "body" in response.get_json()["error"]["fields"]
    assert TicketComment.query.count() == 0


# ----------------------------------------------------------------------- pages


def test_employee_dashboard_uses_real_ticket_data(client, catalog):
    create_ticket(client, catalog["users"]["employee"])

    act_as(client, catalog["users"]["employee"])
    response = client.get("/employee")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Open tickets" in html
    assert "Raise a ticket" in html
    assert "INC000001" in html
    assert "Wi-Fi keeps disconnecting" in html


def test_employee_ticket_pages_render(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]

    act_as(client, catalog["users"]["employee"])
    listing = client.get("/employee/tickets")
    assert listing.status_code == 200
    assert number in listing.get_data(as_text=True)

    form = client.get("/employee/tickets/new")
    assert form.status_code == 200
    form_html = form.get_data(as_text=True)
    assert 'id="ticket-form"' in form_html
    assert "Service Desk" in form_html

    detail = client.get(f"/tickets/{number}")
    assert detail.status_code == 200
    detail_html = detail.get_data(as_text=True)
    assert "Wi-Fi keeps disconnecting" in detail_html
    assert "Ticket details" in detail_html
    assert "Status history" in detail_html


def test_ticket_detail_page_hides_internal_notes_from_employee(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]
    ticket = Ticket.query.one()
    ticket.assigned_technician = catalog["users"]["technician"]
    db.session.commit()

    act_as(client, catalog["users"]["technician"])
    client.post(
        f"/api/v1/tickets/{number}/comments",
        json={"body": "Internal-only diagnosis.", "is_internal": True},
    )

    act_as(client, catalog["users"]["employee"])
    html = client.get(f"/tickets/{number}").get_data(as_text=True)
    assert "Internal-only diagnosis." not in html

    act_as(client, catalog["users"]["manager"])
    manager_html = client.get(f"/tickets/{number}").get_data(as_text=True)
    assert "Internal-only diagnosis." in manager_html


def test_employee_cannot_open_another_employees_ticket_page(client, catalog):
    created = create_ticket(client, catalog["users"]["employee"])
    number = created.get_json()["data"]["ticket"]["ticket_number"]

    act_as(client, catalog["users"]["other_employee"])
    response = client.get(f"/tickets/{number}")
    assert response.status_code == 403
    assert "Access denied" in response.get_data(as_text=True)


def test_ticket_pages_require_login(client, catalog):
    response = client.get("/employee/tickets")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")

    response = client.get("/tickets/INC000001")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
