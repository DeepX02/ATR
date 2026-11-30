"""Ticket API: creation, scoped listing, detail, comments, and technician workflow."""

from flask import Blueprint, g, request, url_for

from ..extensions import db
from ..models import (
    AssignmentHistory,
    Notification,
    RoutingHistory,
    StatusHistory,
    Team,
    Ticket,
    User,
)
from ..models.enums import ROLE_EMPLOYEE, ROLE_MANAGER, ROLE_TECHNICIAN
from ..services.ticket_service import (
    TicketError,
    add_comment,
    create_ticket,
    get_ticket_for_user,
    list_tickets as query_tickets,
    ticket_to_dict,
)
from ..utils.auth import login_required, roles_required
from ..utils.responses import error, success
from datetime import datetime

tickets_bp = Blueprint("tickets_api", __name__, url_prefix="/api/v1/tickets")


def _error_response(exc: TicketError):
    return error(exc.code, exc.message, exc.status, exc.fields)


def _payload() -> dict:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise TicketError(
            "invalid_request",
            "A JSON request body is required.",
            400,
        )
    return payload


@tickets_bp.get("")
@login_required
def list_tickets():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)

    try:
        result = query_tickets(
            g.user,
            status=request.args.get("status") or None,
            priority=request.args.get("priority") or None,
            category=request.args.get("category") or None,
            q=request.args.get("q") or None,
            page=page,
            per_page=per_page,
        )
    except TicketError as exc:
        return _error_response(exc)

    return success(
        [ticket_to_dict(ticket, g.user) for ticket in result.items],
        meta={
            "page": result.page,
            "per_page": result.per_page,
            "total": result.total,
            "pages": result.pages,
            "has_prev": result.has_prev,
            "has_next": result.has_next,
        },
    )


@tickets_bp.post("")
@roles_required(ROLE_EMPLOYEE)
def create():
    try:
        payload = _payload()
    except TicketError as exc:
        return _error_response(exc)

    try:
        ticket = create_ticket(
            requester=g.user,
            short_description=payload.get("short_description"),
            detailed_description=payload.get("detailed_description"),
            additional_info=payload.get("additional_info"),
            priority=payload.get("priority"),
            category_name=payload.get("category"),
        )
    except TicketError as exc:
        return _error_response(exc)

    return (
        success(
            {
                "ticket": ticket_to_dict(ticket, g.user, include_thread=True),
                "redirect": url_for(
                    "pages.ticket_detail", number=ticket.ticket_number
                ),
            },
            201,
        )
    )


@tickets_bp.get("/<ticket_number>")
@login_required
def detail(ticket_number):
    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
    except TicketError as exc:
        return _error_response(exc)

    return success(
        {
            "ticket": ticket_to_dict(
                ticket,
                g.user,
                include_thread=True,
            )
        }
    )


@tickets_bp.post("/<ticket_number>/comments")
@login_required
def create_comment(ticket_number):
    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
        payload = _payload()
        comment = add_comment(
            ticket,
            g.user,
            payload.get("body"),
            bool(payload.get("is_internal", False)),
        )
    except TicketError as exc:
        return _error_response(exc)

    return success(
        {
            "comment": {
                "id": comment.id,
                "body": comment.body,
                "is_internal": comment.is_internal,
                "created_at": comment.created_at.isoformat(timespec="seconds") + "Z",
            },
            "ticket_number": ticket.ticket_number,
        },
        201,
    )


@tickets_bp.get("/notifications")
@login_required
def user_notifications():
    """Get all notifications for the logged-in user."""
    notifications = Notification.query.filter_by(recipient_id=g.user.id).order_by(
        Notification.created_at.desc()
    ).all()

    return success(
        [
            {
                "id": n.id,
                "type": n.type,
                "message": n.message,
                "ticket_id": n.ticket_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(timespec="seconds") + "Z",
            }
            for n in notifications
        ]
    )


@tickets_bp.post("/notifications/<int:notification_id>/read")
@login_required
def mark_notification_read(notification_id):
    """Mark a notification as read."""
    notification = Notification.query.get_or_404(notification_id)

    # Only the recipient can mark it as read
    if notification.recipient_id != g.user.id:
        return error("forbidden", "You do not have permission to modify this notification.", 403)

    notification.is_read = True
    db.session.commit()

    return success({"message": "Notification marked as read."})


@tickets_bp.post("/<ticket_number>/assign-notification")
@login_required
def ticket_assign_notification(ticket_number):
    """Send assignment notification to technician and requester."""
    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
    except TicketError as exc:
        return _error_response(exc)

    from backend.app.services.notification_service import send_assignment_notification

    result = send_assignment_notification(ticket, g.user)
    return success(result)


@tickets_bp.post("/<ticket_number>/resolve-notification")
@login_required
def ticket_resolve_notification(ticket_number):
    """Send resolution notification to technician and requester."""
    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
    except TicketError as exc:
        return _error_response(exc)

    from backend.app.services.notification_service import send_resolution_notification

    result = send_resolution_notification(ticket, g.user)
    return success(result)


@tickets_bp.get("/<ticket_number>/assignments")
@login_required
def ticket_assignments(ticket_number):
    """Get assignment history for a ticket."""
    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
    except TicketError as exc:
        return _error_response(exc)

    histories = AssignmentHistory.query.filter_by(ticket_id=ticket.id).order_by(
        AssignmentHistory.id.desc()
    ).all()

    return success(
        [
            {
                "id": h.id,
                "previous_technician_id": h.previous_technician_id,
                "new_technician_id": h.new_technician_id,
                "assigned_by": h.assigned_by_user_id,
                "assignment_reason": h.assignment_reason,
                "created_at": h.created_at.isoformat(timespec="seconds") + "Z",
            }
            for h in histories
        ]
    )


@tickets_bp.post("/<ticket_number>/start")
@login_required
def ticket_start(ticket_number):
    """Mark ticket as in progress - sets first_response_at."""
    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
    except TicketError as exc:
        return _error_response(exc)

    # Only the assigned technician can start work
    if ticket.assigned_technician_id != g.user.id:
        return error(
            "forbidden",
            "This ticket is not assigned to you.",
            403,
        )

    if ticket.first_response_at is not None:
        return error(
            "validation_error",
            "This ticket already has a start time.",
            422,
        )

    previous_status = ticket.status
    ticket.first_response_at = datetime.utcnow()
    ticket.status = "In Progress"
    ticket.updated_at = datetime.utcnow()
    db.session.add(
        StatusHistory(
            ticket=ticket,
            previous_status=previous_status,
            new_status="In Progress",
            changed_by=g.user.id,
        )
    )
    db.session.commit()

    return success(
        {
            "ticket": ticket_to_dict(ticket, g.user),
            "message": "Work started - first response time recorded.",
        }
    )


@tickets_bp.post("/<ticket_number>/resolve")
@login_required
def ticket_resolve(ticket_number):
    """Mark ticket as resolved."""
    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
    except TicketError as exc:
        return _error_response(exc)

    # Only the assigned technician can resolve
    if ticket.assigned_technician_id != g.user.id:
        return error(
            "forbidden",
            "This ticket is not assigned to you.",
            403,
        )

    previous_status = ticket.status
    previous_technician_id = ticket.assigned_technician_id
    now = datetime.utcnow()

    ticket.status = "Resolved"
    ticket.resolved_at = now
    ticket.closed_at = now
    ticket.updated_at = now
    ticket.assignment_state = "unassigned"
    ticket.assigned_technician_id = None

    db.session.add(
        StatusHistory(
            ticket=ticket,
            previous_status=previous_status,
            new_status="Resolved",
            changed_by=g.user.id,
        )
    )
    db.session.add(
        AssignmentHistory(
            ticket=ticket,
            previous_technician_id=previous_technician_id,
            new_technician_id=None,
            assigned_by_user_id=g.user.id,
            assignment_reason="Ticket resolved by technician.",
        )
    )
    db.session.commit()

    return success(
        {
            "ticket": ticket_to_dict(ticket, g.user),
            "message": "Ticket resolved and returned to triage.",
        }
    )


@tickets_bp.post("/<ticket_number>/unassign")
@login_required
def ticket_unassign(ticket_number):
    """ technician-initiated unassignment - resets ticket to New."""
    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
    except TicketError as exc:
        return _error_response(exc)

    # Only the assigned technician can unassign
    if ticket.assigned_technician_id != g.user.id:
        return error(
            "forbidden",
            "This ticket is not assigned to you.",
            403,
        )

    previous_status = ticket.status
    previous_technician_id = ticket.assigned_technician_id
    now = datetime.utcnow()

    ticket.status = "New"
    ticket.assignment_state = "unassigned"
    ticket.resolved_at = None
    ticket.closed_at = None
    ticket.first_response_at = None
    ticket.assigned_technician_id = None
    ticket.updated_at = now

    db.session.add(
        AssignmentHistory(
            ticket=ticket,
            previous_technician_id=previous_technician_id,
            new_technician_id=None,
            assigned_by_user_id=g.user.id,
            assignment_reason="Technician unassigned ticket.",
        )
    )
    db.session.add(
        StatusHistory(
            ticket=ticket,
            previous_status=previous_status,
            new_status="New",
            changed_by=g.user.id,
        )
    )
    db.session.commit()

    return success(
        {
            "ticket": ticket_to_dict(ticket, g.user),
            "message": "Ticket unassigned and returned to New state.",
        }
    )

################## Phase 9: Manager Dashboard and Analytics ##################


@tickets_bp.get("/manager/dashboard")
@login_required
def manager_dashboard():
    """Manager dashboard with workload analytics and SLA reports."""
    # Only managers can access this
    if g.user.role != ROLE_MANAGER:
        return error("forbidden", "Manager access required.", 403)

    from datetime import timedelta

    # Tickets per technician (active: Assigned, In Progress)
    tech_workload = (
        db.session.query(
            User.name,
            User.id,
            db.func.count(Ticket.id).label("active_tickets"),
        )
        .join(Ticket, Ticket.assigned_technician_id == User.id)
        .filter(
            User.role == ROLE_TECHNICIAN,
            Ticket.status.in_(["Assigned", "In Progress"]),
        )
        .group_by(User.id)
        .order_by(db.func.count(Ticket.id).desc())
        .all()
    )

    # SLA report - breached and upcoming
    now = datetime.utcnow()
    upcoming_deadline = now + timedelta(hours=24)
    
    sla_breached = (
        db.session.query(Ticket)
        .filter(
            Ticket.status.in_(["Assigned", "In Progress"]),
            Ticket.sla_deadline < now,
        )
        .count()
    )
    
    sla_upcoming = (
        db.session.query(Ticket)
        .filter(
            Ticket.status.in_(["Assigned", "In Progress"]),
            Ticket.sla_deadline.between(now, upcoming_deadline),
        )
        .count()
    )
    
    # Ticket status distribution
    status_dist = (
        db.session.query(Ticket.status, db.func.count(Ticket.id))
        .group_by(Ticket.status)
        .all()
    )
    
    # Recent assignment history
    recent_assignments = (
        db.session.query(AssignmentHistory, User.name.label("technician_name"))
        .join(User, AssignmentHistory.new_technician_id == User.id)
        .order_by(AssignmentHistory.created_at.desc())
        .limit(10)
        .all()
    )
    
    return success(
        {
            "workload_by_technician": [
                {
                    "technician_name": w.name,
                    "technician_id": w.id,
                    "active_tickets": w.active_tickets,
                }
                for w in tech_workload
            ],
            "sla_report": {
                "breached": sla_breached,
                "upcoming_24h": sla_upcoming,
            },
            "status_distribution": [
                {"status": s, "count": c} for s, c in status_dist
            ],
            "recent_assignments": [
                {
                    "technician": tech_name,
                    "created_at": ah.created_at.isoformat(timespec="seconds") + "Z",
                    "ticket_count": db.session.query(AssignmentHistory)
                    .filter_by(new_technician_id=ah.new_technician_id)
                    .count(),
                }
                for ah, tech_name in recent_assignments
            ],
            "generated_at": now.isoformat(timespec="seconds") + "Z",
        }
    )


@tickets_bp.post("/<ticket_number>/manual-assign")
@login_required
def manual_assign_ticket(ticket_number):
    """Manager manually assigns (or reassigns) a ticket to a technician."""
    if g.user.role != ROLE_MANAGER:
        return error("forbidden", "Manager access required.", 403)

    try:
        ticket = get_ticket_for_user(ticket_number, g.user)
        payload = _payload()
    except TicketError as exc:
        return _error_response(exc)

    technician_id = payload.get("technician_id")

    if not technician_id:
        return error("invalid_request", "technician_id is required.", 400)
    try:
        technician_id = int(technician_id)
    except (TypeError, ValueError):
        return error("invalid_request", "technician_id must be a number.", 400)

    tech = db.session.get(User, technician_id)
    if not tech or tech.role != ROLE_TECHNICIAN:
        return error("not_found", "Technician not found.", 404)
    if not tech.is_active:
        return error("validation_error", "This technician account is disabled.", 422)

    # Optional department (team) chosen in the manager's first dropdown.
    department_id = payload.get("department_id")
    department = None
    if department_id not in (None, ""):
        try:
            department_id = int(department_id)
        except (TypeError, ValueError):
            return error("invalid_request", "department_id must be a number.", 400)
        department = db.session.get(Team, department_id)
        if department is None or not department.is_active:
            return error("not_found", "Department not found.", 404)
        if tech.team_id != department.id:
            return error(
                "validation_error",
                "The selected technician does not belong to that department.",
                422,
            )

    previous_status = ticket.status
    previous_technician_id = ticket.assigned_technician_id
    previous_team_id = ticket.team_id
    now = datetime.utcnow()

    ticket.assigned_technician_id = tech.id
    ticket.assignment_state = "assigned"
    # Reassignment must not reopen work that is already in progress/pending.
    if ticket.status in ("New", "Assigned"):
        ticket.status = "Assigned"
    if department is not None and ticket.team_id != department.id:
        ticket.team_id = department.id
        db.session.add(
            RoutingHistory(
                ticket=ticket,
                previous_team_id=previous_team_id,
                new_team_id=department.id,
                routed_by_user_id=g.user.id,
                reason="Manual assignment by manager.",
            )
        )
    ticket.updated_at = now
    tech.last_assigned_at = now

    db.session.add(
        AssignmentHistory(
            ticket=ticket,
            previous_technician_id=previous_technician_id,
            new_technician_id=tech.id,
            assigned_by_user_id=g.user.id,
            assignment_reason="Manual assignment by manager.",
        )
    )
    if previous_status != ticket.status:
        db.session.add(
            StatusHistory(
                ticket=ticket,
                previous_status=previous_status,
                new_status=ticket.status,
                changed_by=g.user.id,
            )
        )
    db.session.commit()

    message = f"Ticket {ticket.ticket_number} manually assigned to {tech.name}"
    if department is not None:
        message += f" ({department.name})"
    return success(
        {
            "ticket": ticket_to_dict(ticket, g.user),
            "message": message + ".",
        }
    )


################## End Phase 9 ##################
