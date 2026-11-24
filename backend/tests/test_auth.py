"""Authentication, session and role-authorization tests."""

import re

import pytest

from backend.app.extensions import db
from backend.app.models import User


@pytest.fixture()
def accounts(app):
    users = {
        "manager": User(name="Mia Manager", email="manager@test.local", role="manager"),
        "employee": User(name="Evan Employee", email="employee@test.local", role="employee"),
        "technician": User(
            name="Tara Technician", email="technician@test.local", role="technician"
        ),
    }
    users["manager"].set_password("Manager@123")
    users["employee"].set_password("Employee@123")
    users["technician"].set_password("Technician@123")

    inactive = User(
        name="Ivan Inactive",
        email="inactive@test.local",
        role="employee",
        is_active=False,
    )
    inactive.set_password("Inactive@123")
    users["inactive"] = inactive

    db.session.add_all(users.values())
    db.session.commit()
    return users


def login(client, email, password):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )


# --------------------------------------------------------------------- login


def test_login_success_sets_session_and_redirects_employee(client, accounts):
    response = login(client, "employee@test.local", "Employee@123")

    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["data"]["redirect"] == "/employee"
    assert body["data"]["user"]["role"] == "employee"
    assert body["data"]["user"]["email"] == "employee@test.local"
    assert "password_hash" not in response.get_data(as_text=True)

    with client.session_transaction() as session:
        assert session["user_id"] == accounts["employee"].id
        assert session.permanent is True


@pytest.mark.parametrize(
    "email,password,redirect",
    [
        ("manager@test.local", "Manager@123", "/manager"),
        ("technician@test.local", "Technician@123", "/technician"),
    ],
)
def test_login_redirects_each_role(client, accounts, email, password, redirect):
    response = login(client, email, password)
    assert response.status_code == 200
    assert response.get_json()["data"]["redirect"] == redirect


def test_login_rejects_wrong_password(client, accounts):
    response = login(client, "employee@test.local", "wrong-password")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "invalid_credentials"


def test_login_rejects_unknown_email(client, accounts):
    response = login(client, "nobody@test.local", "Employee@123")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "invalid_credentials"


def test_login_rejects_inactive_account(client, accounts):
    response = login(client, "inactive@test.local", "Inactive@123")
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "account_disabled"


def test_login_requires_email_and_password(client, accounts):
    response = client.post("/api/v1/auth/login", json={"email": "", "password": ""})
    assert response.status_code == 422
    fields = response.get_json()["error"]["fields"]
    assert "email" in fields and "password" in fields


# ------------------------------------------------------------------------ me


def test_me_requires_authentication(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.get_json()["error"]["code"] == "unauthorized"


def test_me_returns_current_user(client, accounts):
    login(client, "technician@test.local", "Technician@123")
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    user = response.get_json()["data"]["user"]
    assert user["email"] == "technician@test.local"
    assert user["role"] == "technician"
    assert "password_hash" not in response.get_data(as_text=True)


def test_disabled_account_session_is_invalidated(client, accounts):
    with client.session_transaction() as session:
        session["user_id"] = accounts["inactive"].id

    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


# -------------------------------------------------------------------- logout


def test_logout_clears_session(client, accounts):
    login(client, "employee@test.local", "Employee@123")
    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 200
    assert response.get_json()["success"] is True

    assert client.get("/api/v1/auth/me").status_code == 401


# ------------------------------------------------------------------ page/roles


def test_employee_page_requires_login(client, accounts):
    response = client.get("/employee")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_employee_can_open_own_dashboard(client, accounts):
    login(client, "employee@test.local", "Employee@123")
    response = client.get("/employee")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Evan" in html
    assert "Employee Dashboard" in html
    assert "Incident workspace" in html


def test_employee_cannot_open_manager_dashboard(client, accounts):
    login(client, "employee@test.local", "Employee@123")
    response = client.get("/manager")

    assert response.status_code == 403
    assert "Access denied" in response.get_data(as_text=True)


def test_technician_cannot_open_employee_dashboard(client, accounts):
    login(client, "technician@test.local", "Technician@123")
    assert client.get("/employee").status_code == 403


def test_manager_can_open_manager_dashboard(client, accounts):
    login(client, "manager@test.local", "Manager@123")
    response = client.get("/manager")

    assert response.status_code == 200
    assert "Manager Dashboard" in response.get_data(as_text=True)


def test_root_redirects_to_login_when_anonymous(client, accounts):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_root_redirects_to_role_dashboard_when_authenticated(client, accounts):
    login(client, "manager@test.local", "Manager@123")
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/manager")


def test_login_page_redirects_authenticated_user(client, accounts):
    login(client, "employee@test.local", "Employee@123")
    response = client.get("/login")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/employee")


# ----------------------------------------------------------------------- CSRF


def test_login_requires_csrf_token(app, client, accounts):
    app.config["WTF_CSRF_ENABLED"] = True

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "employee@test.local", "password": "Employee@123"},
    )
    assert blocked.status_code == 400
    assert blocked.get_json()["error"]["code"] == "csrf_error"

    page = client.get("/login")
    assert page.status_code == 200
    match = re.search(
        r'name="csrf-token" content="([^"]+)"', page.get_data(as_text=True)
    )
    assert match is not None

    allowed = client.post(
        "/api/v1/auth/login",
        json={"email": "employee@test.local", "password": "Employee@123"},
        headers={"X-CSRFToken": match.group(1)},
    )
    assert allowed.status_code == 200


def test_public_login_page_renders_csrf_meta(client, accounts):
    response = client.get("/login")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'name="csrf-token"' in html
    assert "Sign in to your workspace" in html
