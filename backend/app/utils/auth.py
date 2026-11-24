"""Session authentication helpers and role-based access decorators.

Authorization is always enforced on the backend. The frontend only hides or
shows navigation; it is never the security boundary.
"""

from functools import wraps

from flask import g, redirect, render_template, request, session, url_for

from ..extensions import db
from ..models import User
from .responses import error

ROLE_HOME_ENDPOINTS = {
    "employee": "pages.employee_dashboard",
    "technician": "pages.technician_dashboard",
    "manager": "pages.manager_dashboard",
}


def dashboard_url(user=None) -> str:
    """Return the home page URL for a user (or the login page)."""
    user = user or g.get("user")
    if user is None:
        return url_for("pages.login")
    endpoint = ROLE_HOME_ENDPOINTS.get(user.role)
    return url_for(endpoint) if endpoint else url_for("pages.login")


def is_api_request() -> bool:
    return request.path.startswith("/api/")


def load_logged_in_user() -> None:
    """Load the session user into ``g`` and invalidate disabled accounts."""
    user_id = session.get("user_id")
    g.user = db.session.get(User, user_id) if user_id else None
    if g.user is not None and not g.user.is_active:
        session.clear()
        g.user = None


def _unauthorized():
    if is_api_request():
        return error("unauthorized", "Authentication required.", 401)
    return redirect(url_for("pages.login"))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            return _unauthorized()
        return view(*args, **kwargs)

    return wrapped


def roles_required(*roles):
    """Allow only the given roles; unauthenticated users go to the login page."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.get("user") is None:
                return _unauthorized()
            if g.user.role not in roles:
                if is_api_request():
                    return error(
                        "forbidden",
                        "You do not have permission to perform this action.",
                        403,
                    )
                return render_template("errors/403.html"), 403
            return view(*args, **kwargs)

        return wrapped

    return decorator
