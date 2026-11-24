"""Authentication API: login, logout, current user."""

from flask import Blueprint, g, request, session

from ..models import User
from ..utils.auth import dashboard_url, login_required
from ..utils.responses import error, success

auth_bp = Blueprint("auth_api", __name__, url_prefix="/api/v1/auth")


@auth_bp.post("/login")
def login():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error("invalid_request", "A JSON request body is required.", 400)

    email = str(payload.get("email", "")).strip().lower()
    password = payload.get("password", "")

    fields = {}
    if not email:
        fields["email"] = "Email is required."
    if not password:
        fields["password"] = "Password is required."
    if fields:
        return error("validation_error", "Please complete all fields.", 422, fields)

    user = User.query.filter_by(email=email).first()

    # Same message for unknown email and wrong password (no account enumeration).
    if user is None or not user.check_password(password):
        return error("invalid_credentials", "Invalid email or password.", 401)

    if not user.is_active:
        return error(
            "account_disabled",
            "This account is disabled. Contact the system administrator.",
            403,
        )

    session.clear()
    session["user_id"] = user.id
    session.permanent = True

    return success({"user": user.to_dict(), "redirect": dashboard_url(user)})


@auth_bp.post("/logout")
def logout():
    session.clear()
    return success({"message": "Signed out."})


@auth_bp.get("/me")
@login_required
def me():
    return success({"user": g.user.to_dict()})
