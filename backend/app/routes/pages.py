"""HTML page routes: login, dashboards, employee tickets and ticket detail."""

from flask import (
    Blueprint,
    abort,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from ..models import Category, Ticket
from ..models.enums import (
    CATEGORIES,
    PRIORITIES,
    PRIORITY_MEDIUM,
    ROLE_EMPLOYEE,
    STATUSES,
)
from ..services.ticket_service import (
    EMPLOYEE_CATEGORY_CHOICES,
    TicketError,
    get_ticket_for_user,
    list_tickets,
    requester_stats,
    visible_comments,
)
from ..utils.auth import dashboard_url, login_required, roles_required

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def index():
    if g.get("user") is not None:
        return redirect(dashboard_url())
    return redirect(url_for("pages.login"))


@pages_bp.get("/login")
def login():
    if g.get("user") is not None:
        return redirect(dashboard_url())
    return render_template("login.html", page_title="Sign in")


@pages_bp.get("/employee")
@roles_required("employee")
def employee_dashboard():
    recent = (
        Ticket.query.filter_by(requester_id=g.user.id)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .limit(5)
        .all()
    )
    return render_template(
        "employee/dashboard.html",
        page_title="Employee Dashboard",
        stats=requester_stats(g.user.id),
        recent_tickets=recent,
    )


@pages_bp.get("/employee/tickets")
@roles_required("employee")
def employee_tickets():
    status = request.args.get("status", "")
    if status and status not in STATUSES:
        status = ""
    category = request.args.get("category", "")
    if category and category not in CATEGORIES:
        category = ""
    query = (request.args.get("q") or "").strip()[:100]
    page = max(request.args.get("page", 1, type=int), 1)

    result = list_tickets(
        g.user,
        status=status or None,
        category=category or None,
        q=query or None,
        page=page,
    )
    return render_template(
        "employee/tickets.html",
        page_title="My Tickets",
        tickets=result.items,
        pagination=result,
        statuses=STATUSES,
        categories=Category.query.order_by(Category.name).all(),
        filters={"status": status, "category": category, "q": query},
    )


@pages_bp.get("/employee/tickets/new")
@roles_required("employee")
def new_ticket():
    return render_template(
        "employee/new_ticket.html",
        page_title="Raise a Ticket",
        priorities=PRIORITIES,
        default_priority=PRIORITY_MEDIUM,
        categories=EMPLOYEE_CATEGORY_CHOICES,
    )


@pages_bp.get("/tickets/<number>")
@login_required
def ticket_detail(number):
    try:
        ticket = get_ticket_for_user(number, g.user)
    except TicketError as exc:
        if exc.status == 403:
            return render_template("errors/403.html"), 403
        abort(404)

    return render_template(
        "tickets/detail.html",
        page_title=ticket.ticket_number,
        ticket=ticket,
        comments=visible_comments(ticket, g.user),
        status_events=sorted(
            ticket.status_history, key=lambda event: event.created_at
        ),
        can_write_internal=g.user.role != ROLE_EMPLOYEE,
    )


@pages_bp.get("/technician")
@roles_required("technician")
def technician_dashboard():
    return render_template(
        "technician/dashboard.html",
        page_title="Technician Dashboard",
    )


@pages_bp.get("/manager")
@roles_required("manager")
def manager_dashboard():
    return render_template(
        "manager/dashboard.html",
        page_title="Manager Dashboard",
    )
