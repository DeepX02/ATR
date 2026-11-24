"""Notification service for technician/requester notifications and SLA checking."""

from backend.app.extensions import db
from backend.app.models import Notification, Ticket, User
from backend.app.services.assignment_service import assign_ticket, release_ticket
from backend.app.services.sla_service import deadline_for
from backend.app.utils.time import utcnow


def send_assignment_notification(ticket: Ticket, assigning_user: User | None = None) -> dict:
    """Send assignment notification to technician and requester.

    Creates notifications for:
    - The assigned technician (new assignment)
    - The requester (ticket assigned)

    Returns a dict with notification info.
    """
    from backend.app.services import assignment_service

    # Notification for the technician
    tech_notif = Notification(
        recipient_id=ticket.assigned_technician_id,
        ticket_id=ticket.id,
        type="assignment",
        message=f"Ticket {ticket.ticket_number} has been assigned to you.",
    )
    db.session.add(tech_notif)

    # Notification for the requester
    req_notif = Notification(
        recipient_id=ticket.requester_id,
        ticket_id=ticket.id,
        type="assignment",
        message=f"Ticket {ticket.ticket_number} has been assigned.",
    )
    db.session.add(req_notif)

    db.session.commit()

    return {
        "technician_notification_id": tech_notif.id,
        "requester_notification_id": req_notif.id,
        "message": "Assignment notifications sent.",
    }


def send_resolution_notification(ticket: Ticket, releasing_user: User | None = None) -> dict:
    """Send resolution notification to technician and requester.

    Creates notifications for:
    - The assigned technician (ticket resolved)
    - The requester (ticket resolved)

    Returns a dict with notification info.
    """
    # Notification for the technician
    tech_notif = Notification(
        recipient_id=ticket.assigned_technician_id,
        ticket_id=ticket.id,
        type="resolution",
        message=f"Ticket {ticket.ticket_number} has been resolved.",
    )
    db.session.add(tech_notif)

    # Notification for the requester
    req_notif = Notification(
        recipient_id=ticket.requester_id,
        ticket_id=ticket.id,
        type="resolution",
        message=f"Ticket {ticket.ticket_number} has been resolved.",
    )
    db.session.add(req_notif)

    db.session.commit()

    return {
        "technician_notification_id": tech_notif.id,
        "requester_notification_id": req_notif.id,
        "message": "Resolution notifications sent.",
    }


def check_sla_breaches() -> list:
    """Check for SLA breaches and return list of breached tickets.

    Returns a list of ticket numbers that have breached their SLA deadlines.
    This is intended to be run as a background worker.
    """
    from backend.app.models import SlaConfig

    breached = []
    now = utcnow()

    # Find tickets with status Assigned/In Progress that have passed their deadline
    breached_tickets = (
        db.session.query(Ticket)
        .filter(
            Ticket.status.in_(["Assigned", "In Progress"]),
            Ticket.sla_deadline < now,
        )
        .all()
    )

    for ticket in breached_tickets:
        breached.append(ticket.ticket_number)

    return breached