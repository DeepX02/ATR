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

from datetime import datetime, timedelta

from ..extensions import db
from ..models import AssignmentHistory, Category, Team, Ticket, User
from ..models.enums import (
    CATEGORIES,
    PRIORITIES,
    PRIORITY_MEDIUM,
    ROLE_EMPLOYEE,
    ROLE_TECHNICIAN,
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

    is_manager = g.user.role == "manager"
    is_assigned_technician = (
        g.user.role == "technician"
        and ticket.assigned_technician_id == g.user.id
    )
    technicians = (
        User.query.filter_by(role=ROLE_TECHNICIAN, is_active=True)
        .order_by(User.name)
        .all()
        if is_manager
        else []
    )
    departments = (
        Team.query.filter_by(is_active=True).order_by(Team.name).all()
        if is_manager
        else []
    )

    return render_template(
        "tickets/detail.html",
        page_title=ticket.ticket_number,
        ticket=ticket,
        comments=visible_comments(ticket, g.user),
        status_events=sorted(
            ticket.status_history, key=lambda event: event.created_at
        ),
        can_write_internal=g.user.role != ROLE_EMPLOYEE,
        is_manager=is_manager,
        is_assigned_technician=is_assigned_technician,
        technicians=technicians,
        departments=departments,
    )


@pages_bp.get("/technician")
@roles_required("technician")
def technician_dashboard():
    from backend.app.models import Ticket
    from backend.app.models.enums import OPEN_STATUSES

    assigned_tickets = (
        Ticket.query.filter(Ticket.assigned_technician_id == g.user.id)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .all()
    )
    return render_template(
        "technician/dashboard.html",
        page_title="Technician Dashboard",
        assigned_tickets=assigned_tickets,
    )


@pages_bp.get("/manager")
@roles_required("manager")
def manager_dashboard():
    """Manager dashboard: live workload, SLA, status mix and the ticket queue."""
    now = datetime.utcnow()

    tech_workload = (
        db.session.query(
            User.id,
            User.name,
            db.func.count(Ticket.id).label("active_tickets"),
        )
        .join(Ticket, Ticket.assigned_technician_id == User.id)
        .filter(
            User.role == ROLE_TECHNICIAN,
            Ticket.status.in_(["Assigned", "In Progress", "Pending"]),
        )
        .group_by(User.id, User.name)
        .order_by(db.func.count(Ticket.id).desc())
        .all()
    )

    sla_breached = (
        Ticket.query.filter(
            Ticket.status.in_(["Assigned", "In Progress", "Pending"]),
            Ticket.sla_deadline.isnot(None),
            Ticket.sla_deadline < now,
        ).count()
    )
    sla_upcoming = (
        Ticket.query.filter(
            Ticket.status.in_(["Assigned", "In Progress", "Pending"]),
            Ticket.sla_deadline.between(now, now + timedelta(hours=24)),
        ).count()
    )

    status_counts = dict(
        db.session.query(Ticket.status, db.func.count(Ticket.id))
        .group_by(Ticket.status)
        .all()
    )

    recent_tickets = (
        Ticket.query.order_by(Ticket.updated_at.desc(), Ticket.id.desc())
        .limit(10)
        .all()
    )

    technicians = (
        User.query.filter_by(role=ROLE_TECHNICIAN, is_active=True)
        .order_by(User.name)
        .all()
    )

    return render_template(
        "manager/dashboard.html",
        page_title="Manager Dashboard",
        tech_workload=tech_workload,
        sla_breached=sla_breached,
        sla_upcoming=sla_upcoming,
        status_counts=status_counts,
        statuses=STATUSES,
        recent_tickets=recent_tickets,
        technicians=technicians,
    )
