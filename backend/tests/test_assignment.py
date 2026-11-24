"""Phase 6 assignment engine tests.

Tests cover:
  - lowest-workload assignment with tie-break by last_assigned_at
  - no-eligible-technician case (manager notification path)
  - double-assignment guard
  - release_ticket resets ticket to New
"""

from datetime import datetime

import pytest

from backend.app.extensions import db
from backend.app.models import (
    AssignmentHistory,
    StatusHistory,
    Ticket,
    User,
    Category,
    RoutingRule,
    Team,
    SlaConfig,
)


def act_as(client, role):
    with client.session_transaction() as session:
        if role == "manager":
            session["user_id"] = 4  # manager id
        elif role == "employee":
            session["user_id"] = 1  # employee id
        session.permanent = True


@pytest.fixture()
def assignment_catalog(app):
    """Set up a minimal database with teams, users, categories, and tickets."""
    # Teams
    teams = {
        "network": Team(name="Network Team", description="Network support"),
        "hardware": Team(name="Hardware Team", description="Hardware support"),
        "application": Team(name="Application Team", description="Application support"),
        "service_desk": Team(name="Service Desk", description="Triage queue"),
    }
    for t in teams.values():
        db.session.add(t)
    db.session.flush()

    # Categories + routing rules
    categories = {
        "Network": Category(name="Network", description="Network issues"),
        "Hardware": Category(name="Hardware", description="Hardware issues"),
        "Application": Category(name="Application", description="Application issues"),
        "Unclassified": Category(name="Unclassified", description="Triage queue"),
    }
    for c in categories.values():
        db.session.add(c)
    db.session.flush()

    routing = {
        "Network": teams["network"],
        "Hardware": teams["hardware"],
        "Application": teams["application"],
        "Unclassified": teams["service_desk"],
    }
    for cat_name, team in routing.items():
        db.session.add(
            RoutingRule(category=categories[cat_name], team=team, is_active=True)
        )
    db.session.flush()

    # Users with passwords
    techs = {}
    for name, email, team_name in [
        ("TechA", "techA@test.local", "network"),
        ("TechB", "techB@test.local", "hardware"),
        ("TechC", "techC@test.local", "application"),
    ]:
        user = User(name=name, email=email, role="technician", team=teams[team_name], availability="available")
        user.set_password("Technician@123")
        db.session.add(user)
        techs[name] = user

    manager = User(name="Manager", email="mgr@test.local", role="manager", team=teams["service_desk"])
    manager.set_password("Manager@123")
    db.session.add(manager)

    employees = {}
    for name, email in [("Emp1", "emp1@test.local"), ("Emp2", "emp2@test.local")]:
        user = User(name=name, email=email, role="employee", availability="available")
        user.set_password("Employee@123")
        db.session.add(user)
        employees[name] = user

    db.session.commit()

    return {
        "teams": teams,
        "categories": categories,
        "techs": techs,
        "manager": manager,
        "employees": employees,
    }


def test_lowest_workload_assignment_with_tie_breaker(client, assignment_catalog):
    """Fewer active tickets wins; tie broken by last_assigned_at ASC NULLS FIRST, id ASC."""
    catalog = assignment_catalog

    new_ticket = Ticket(
        ticket_number="INC999999",
        requester=catalog["employees"]["Emp1"],
        short_description="New ticket for assignment test",
        detailed_description="Assign me to the least-busy tech",
        category=catalog["categories"]["Network"],
        priority="Medium",
        status="New",
        team=catalog["teams"]["network"],
        assigned_technician=None,
        assignment_state="unassigned",
        sla_deadline=datetime.now(),
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    db.session.add(new_ticket)
    db.session.commit()

    from backend.app.services.assignment_service import assign_ticket

    act_as(client, "manager")

    technician, reason = assign_ticket(new_ticket, catalog["manager"])

    assert technician is not None
    assert technician.name == "TechA"
    assert new_ticket.assigned_technician_id == technician.id
    assert new_ticket.assignment_state == "assigned"
    assert "lowest active workload" in reason.lower()
    hist = AssignmentHistory.query.filter_by(ticket_id=new_ticket.id).one()
    assert hist.new_technician_id == technician.id
    assert hist.previous_technician_id is None


def test_no_eligible_technician(client, assignment_catalog):
    """When no technicians are eligible (unavailable/inactive), ticket stays unassigned."""
    catalog = assignment_catalog

    from backend.app.services.assignment_service import assign_ticket

    # Make all technicians ineligible by setting availability to "unavailable"
    for tech in catalog["techs"].values():
        tech.availability = "unavailable"
    db.session.commit()

    no_team_ticket = Ticket(
        ticket_number="INC999998",
        requester=catalog["employees"]["Emp1"],
        short_description="No-team ticket",
        detailed_description="No team assigned",
        category=catalog["categories"]["Unclassified"],
        priority="Medium",
        status="New",
        team=None,
        assigned_technician=None,
        assignment_state="unassigned",
        sla_deadline=datetime.now(),
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    db.session.add(no_team_ticket)
    db.session.commit()

    act_as(client, "manager")

    from backend.app.services.assignment_service import assign_ticket

    technician, reason = assign_ticket(no_team_ticket, catalog["manager"])

    assert technician is None
    assert no_team_ticket.assignment_state == "unassigned"
    assert "No available technicians" in reason


def test_double_assignment_guard(client, assignment_catalog):
    """If a ticket is already assigned, assign_ticket returns the existing assignment."""
    catalog = assignment_catalog

    # Create an already-assigned ticket
    assigned_ticket = Ticket(
        ticket_number="INC000001",
        requester=catalog["employees"]["Emp1"],
        short_description="Already assigned ticket",
        detailed_description="",
        category=catalog["categories"]["Network"],
        priority="Medium",
        status="Assigned",
        team=catalog["teams"]["network"],
        assigned_technician=catalog["techs"]["TechA"],
        assignment_state="assigned",
        sla_deadline=datetime.now(),
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    db.session.add(assigned_ticket)
    db.session.commit()

    act_as(client, "manager")

    from backend.app.services.assignment_service import assign_ticket

    technician, reason = assign_ticket(assigned_ticket, catalog["manager"])

    assert technician.name == "TechA"
    assert "already assigned" in reason.lower()


def test_release_ticket_resets_ticket(client, assignment_catalog):
    """release_ticket resets a ticket to New/unassigned state."""
    catalog = assignment_catalog
    from backend.app.services.assignment_service import release_ticket

    # Create an assigned ticket
    assigned = Ticket(
        ticket_number="INC000001",
        requester=catalog["employees"]["Emp1"],
        short_description="Ticket to release",
        detailed_description="",
        category=catalog["categories"]["Network"],
        priority="Medium",
        status="Assigned",
        team=catalog["teams"]["network"],
        assigned_technician=catalog["techs"]["TechA"],
        assignment_state="assigned",
        sla_deadline=datetime.now(),
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    db.session.add(assigned)
    db.session.commit()

    assert assigned.assignment_state == "assigned"
    assert assigned.status == "Assigned"

    act_as(client, "manager")

    from backend.app.services.assignment_service import release_ticket

    result = release_ticket(assigned, assignment_catalog["manager"])

    assert "Ticket released" in result
    assert assigned.assignment_state == "unassigned"
    assert assigned.status == "New"
    hist = AssignmentHistory.query.filter_by(ticket_id=assigned.id).order_by(
        AssignmentHistory.id.desc()
    ).one()
    assert hist.new_technician_id is None
    assert hist.previous_technician_id is not None