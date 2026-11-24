"""Phase 2 foundation checks: app startup, connectivity, models and seed data."""

from backend.app.extensions import db
from backend.app.models import (
    AssignmentHistory,
    Notification,
    RoutingHistory,
    SlaConfig,
    StatusHistory,
    Team,
    Ticket,
    User,
)
from backend.app.seed import demo_account_list, seed_demo_data


def test_health_endpoint_reports_database_connection(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "connected"}


def test_seed_demo_data_creates_expected_records(app):
    assert seed_demo_data() is True

    assert Team.query.count() == 4
    assert User.query.count() == 12
    assert Ticket.query.count() == 15
    assert SlaConfig.query.count() == 4
    assert RoutingHistory.query.count() == 15
    assert AssignmentHistory.query.count() == 13
    assert StatusHistory.query.count() > 15
    assert Notification.query.count() == 18

    numbers = sorted(t.ticket_number for t in Ticket.query.all())
    assert numbers[0] == "INC000001"
    assert numbers[-1] == "INC000015"
    assert all(n.startswith("INC") and len(n) == 9 for n in numbers)


def test_seed_demo_data_is_idempotent(app):
    assert seed_demo_data() is True
    assert seed_demo_data() is False
    assert User.query.count() == 12
    assert Ticket.query.count() == 15


def test_demo_accounts_have_working_password_hashes(app):
    seed_demo_data()
    for email, password, role in demo_account_list():
        user = User.query.filter_by(email=email).one()
        assert user.role == role
        assert user.password_hash != password
        assert user.check_password(password) is True
        assert user.check_password("wrong-password") is False


def test_ticket_state_is_consistent(app):
    seed_demo_data()
    for ticket in Ticket.query.all():
        if ticket.assigned_technician_id:
            assert ticket.assignment_state == "assigned"
            assert ticket.status != "New"
        else:
            assert ticket.assignment_state == "unassigned"
            assert ticket.status == "New"
        if ticket.status == "Closed":
            assert ticket.closed_at is not None
            assert ticket.resolved_at is not None
        if ticket.status == "Resolved":
            assert ticket.resolved_at is not None
    db.session.rollback()
