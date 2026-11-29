"""Ticket business rules: creation, scoping, lookups, comments and serialisers.

Authorization is enforced here as well as in the route decorators: employees
only see their own tickets, technicians only their assigned tickets, managers
see everything. The frontend never receives data it may not display.
"""

import secrets
from typing import Any

from sqlalchemy import or_

# Ticket form validation limits
MIN_SHORT_DESCRIPTION = 5
MAX_SHORT_DESCRIPTION = 200
MIN_DETAILED_DESCRIPTION = 10
MAX_DETAILED_DESCRIPTION = 5000
MAX_ADDITIONAL_INFO = 2000
MAX_COMMENT_LENGTH = 4000

from backend.app.extensions import db
from backend.app.models import (
    Category,
    StatusHistory,
    Ticket,
    TicketComment,
)
from backend.app.models.enums import (
    CATEGORY_APPLICATION,
    CATEGORY_HARDWARE,
    CATEGORY_NETWORK,
    CATEGORY_SOURCE_AUTO,
    CATEGORY_SOURCE_EMPLOYEE,
    CATEGORY_UNCLASSIFIED,
    OPEN_STATUSES,
    PRIORITIES,
    PRIORITY_MEDIUM,
    ROLE_EMPLOYEE,
    ROLE_MANAGER,
    ROLE_TECHNICIAN,
    STATUSES,
    STATUS_NEW,
)
from backend.app.utils.time import utcnow
from datetime import timedelta

from backend.app.models.sla import SlaConfig
from backend.app.services.classification_service import TOP_SCORE_MIN, MARGIN_MIN
from backend.app.services.routing_service import route_ticket


def deadline_for(priority: str, start=None):
    """Return the resolution deadline for a priority, or ``None`` if unconfigured."""
    config = SlaConfig.query.filter_by(priority=priority).first()
    if config is None:
        return None
    return (start or utcnow()) + timedelta(hours=config.resolution_hours)


# Categories available to employees when creating a ticket (excluding Unclassified).
EMPLOYEE_CATEGORY_CHOICES = (CATEGORY_NETWORK, CATEGORY_HARDWARE, CATEGORY_APPLICATION)


class TicketError(Exception):
    """A business-rule failure that maps cleanly to an API error response."""

    def __init__(self, code: str, message: str, status: int = 400, fields=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.fields = fields or {}


def _keyword_dict_from_categories(categories) -> dict:
    """Convert SQLAlchemy Category objects to the dict expected by
    classification_service.classify().
    """
    cats = []
    for c in categories:
        cats.append({"name": c.name, "description": c.description or ""})
    from backend.app.services.classification_service import build_keyword_dict

    return build_keyword_dict(cats)


def create_ticket(
    *,
    requester,
    short_description,
    detailed_description,
    priority=None,
    additional_info=None,
    category_name=None,
):
    """Create, route and persist a ticket, then return it.

    The readable ticket number is derived from the auto-increment id after a
    flush, so concurrent inserts can never share a number.
    """
    short_description = (short_description or "").strip()
    detailed_description = (detailed_description or "").strip()
    additional_info = (additional_info or "").strip() or None
    priority = (priority or PRIORITY_MEDIUM).strip()
    category_name = (category_name or "").strip()

    fields = {}
    if not short_description:
        fields["short_description"] = "A short summary is required."
    elif len(short_description) < MIN_SHORT_DESCRIPTION:
        fields["short_description"] = (
            f"Use at least {MIN_SHORT_DESCRIPTION} characters."
        )
    elif len(short_description) > MAX_SHORT_DESCRIPTION:
        fields["short_description"] = (
            f"Keep the summary under {MAX_SHORT_DESCRIPTION} characters."
        )

    if not detailed_description:
        fields["detailed_description"] = "Please describe the problem."
    elif len(detailed_description) < MIN_DETAILED_DESCRIPTION:
        fields["detailed_description"] = (
            f"Use at least {MIN_DETAILED_DESCRIPTION} characters."
        )
    elif len(detailed_description) > MAX_DETAILED_DESCRIPTION:
        fields["detailed_description"] = (
            f"Keep the description under {MAX_DETAILED_DESCRIPTION} characters."
        )

    if additional_info and len(additional_info) > MAX_ADDITIONAL_INFO:
        fields["additional_info"] = (
            f"Keep additional information under {MAX_ADDITIONAL_INFO} characters."
        )

    if priority not in PRIORITIES:
        fields["priority"] = "Choose a valid priority."

    # ------------------------------------------------------------------- classify
    from backend.app.services.classification_service import classify as cls_classify

    if category_name:
        category = Category.query.filter_by(name=category_name, is_active=True).first()
        if category is None or category.name not in EMPLOYEE_CATEGORY_CHOICES:
            fields["category"] = "Choose Network, Hardware, Application or leave it blank."
        else:
            category_source = CATEGORY_SOURCE_EMPLOYEE
            # Run classifier on the text for audit/reason
            cats = Category.query.filter(
                Category.name.in_(EMPLOYEE_CATEGORY_CHOICES), Category.is_active == True
            ).all()
            kw_dict = _keyword_dict_from_categories(cats)
            classification = cls_classify(
                f"{short_description} {detailed_description}", kw_dict
            )
            if classification["category"] == category.name:
                classification_reason = (
                    f"Employee-chosen category '{category.name}' confirmed by classifier "
                    f"(score {classification['score']})."
                )
            else:
                classification_reason = (
                    f"Employee selected '{category.name}', classifier suggested "
                    f"'{classification['category'] or 'Unclassified'}' (score {classification['score']})."
                )
    else:
        cats = Category.query.filter(Category.is_active == True).all()
        kw_dict = _keyword_dict_from_categories(cats)
        classification = cls_classify(
            f"{short_description} {detailed_description}", kw_dict
        )
        if classification["ambiguous"]:
            category = Category.query.filter_by(name="Unclassified", is_active=True).one_or_none()
            if category is None:
                raise TicketError(
                    "configuration_error",
                    "Ticket categories are not configured. Contact the administrator.",
                    500,
                )
            category_source = CATEGORY_SOURCE_AUTO
            classification_reason = (
                "Ambiguous classification; sent to Service Desk triage."
            )
        elif classification["score"] >= TOP_SCORE_MIN and classification["category"] is not None:
            category = Category.query.filter_by(
                name=classification["category"], is_active=True
            ).one_or_none()
            if category is None:
                raise TicketError(
                    "configuration_error",
                    "Ticket categories are not configured. Contact the administrator.",
                    500,
                )
            category_source = CATEGORY_SOURCE_AUTO
            classification_reason = classification["reason"]
        else:
            category = Category.query.filter_by(name="Unclassified", is_active=True).one_or_none()
            if category is None:
                raise TicketError(
                    "configuration_error",
                    "Ticket categories are not configured. Contact the administrator.",
                    500,
                )
            category_source = CATEGORY_SOURCE_AUTO
            classification_reason = classification["reason"]

    if fields:
        raise TicketError(
            "validation_error",
            "Please correct the highlighted fields.",
            422,
            fields,
        )

    # ------------------------------------------------------------------- persist
    now = utcnow()
    ticket = Ticket(
        # Temporary unique placeholder: replaced after flush() using the id.
        ticket_number=f"TMP{secrets.token_hex(4)}",
        requester=requester,
        short_description=short_description,
        detailed_description=detailed_description,
        additional_info=additional_info,
        priority=priority,
        category=category,
        category_source=category_source,
        classification_score=classification["score"],
        classification_reason=classification["reason"],
        classified_at=now,
        assignment_state="unassigned",
        status=STATUS_NEW,
        sla_deadline=deadline_for(priority, now),
        created_at=now,
        updated_at=now,
    )
    db.session.add(ticket)
    db.session.flush()
    ticket.ticket_number = f"INC{ticket.id:06d}"

    db.session.add(
        StatusHistory(
            ticket=ticket,
            previous_status=None,
            new_status=STATUS_NEW,
            changed_by=requester.id,
            created_at=now,
        )
    )

    route_ticket(ticket, actor=requester)
    db.session.commit()
    return ticket


def add_comment(ticket: Ticket, author, body: str, is_internal: bool = False):
    """Add a public reply or an internal staff note."""
    body = (body or "").strip()
    fields = {}
    if not body:
        fields["body"] = "Write a comment before submitting."
    elif len(body) > MAX_COMMENT_LENGTH:
        fields["body"] = "Keep comments under 4000 characters."
    if fields:
        raise TicketError("validation_error", "Please correct the comment.", 422, fields)

    if is_internal and author.role == ROLE_EMPLOYEE:
        raise TicketError(
            "forbidden",
            "Employees cannot create internal notes.",
            403,
        )

    if not can_view_ticket(ticket, author):
        raise TicketError(
            "forbidden",
            "You do not have permission to comment on this ticket.",
            403,
        )

    now = utcnow()
    comment = TicketComment(
        ticket=ticket,
        user=author,
        body=body,
        is_internal=bool(is_internal),
        created_at=now,
    )
    db.session.add(comment)

    if ticket.first_response_at is None and author.role in (
        ROLE_TECHNICIAN,
        ROLE_MANAGER,
    ):
        ticket.first_response_at = now
    ticket.updated_at = now

    db.session.commit()
    return comment


def can_view_ticket(ticket, user) -> bool:
    if user.role == "manager":
        return True
    if user.role == "employee":
        return ticket.requester_id == user.id
    if user.role == "technician":
        return ticket.assigned_technician_id == user.id
    return False


def get_ticket_for_user(ticket_number: str, user) -> Ticket:
    """Return a ticket the user may open, or raise a 404/403 ``TicketError``."""
    number = (ticket_number or "").strip().upper()
    ticket = Ticket.query.filter_by(ticket_number=number).first()
    if ticket is None:
        raise TicketError("not_found", "Ticket not found.", 404)
    if not can_view_ticket(ticket, user):
        raise TicketError(
            "forbidden",
            "You do not have permission to open this ticket.",
            403,
        )
    return ticket


def requester_stats(requester_id: int) -> dict:
    """Live counts for the employee dashboard, from the database only."""
    from backend.app.models.enums import OPEN_STATUSES
    unclassified_id = (
        db.session.query(Category.id).filter(Category.name == "Unclassified").scalar()
    )
    mine = Ticket.query.filter(Ticket.requester_id == requester_id)
    return {
        "total": mine.count(),
        "open": mine.filter(Ticket.status.in_(OPEN_STATUSES)).count(),
        "resolved": mine.filter(Ticket.status.in_(["Resolved", "Closed"])).count(),
        "triage": mine.filter(
            Ticket.status.in_(OPEN_STATUSES),
            Ticket.category_id == unclassified_id if unclassified_id is not None else True,
        ).count(),
    }

def visible_comments(ticket: Ticket, viewer) -> list:
    """Internal notes are never returned to employees."""
    from backend.app.models import TicketComment as TC
    comments = sorted(ticket.comments, key=lambda c: c.created_at)
    if viewer.role == "employee":
        return [c for c in comments if not c.is_internal]
    return comments


def comment_to_dict(comment: TicketComment) -> dict:
    return {
        "id": comment.id,
        "body": comment.body,
        "is_internal": bool(comment.is_internal),
        "created_at": comment.created_at.isoformat(timespec="seconds") + "Z",
        "author": {
            "id": comment.user.id,
            "name": comment.user.name,
            "role": comment.user.role,
        },
    }


def status_event_to_dict(event) -> dict:
    return {
        "previous_status": event.previous_status,
        "new_status": event.new_status,
        "changed_by": (
            {"id": event.changed_by_user.id, "name": event.changed_by_user.name}
            if event.changed_by_user
            else None
        ),
        "created_at": event.created_at.isoformat(timespec="seconds") + "Z",
    }


def ticket_to_dict(ticket: Ticket, viewer, include_thread: bool = False) -> dict:
    data = {
        "id": ticket.id,
        "ticket_number": ticket.ticket_number,
        "short_description": ticket.short_description,
        "detailed_description": ticket.detailed_description,
        "additional_info": ticket.additional_info,
        "status": ticket.status,
        "priority": ticket.priority,
        "category": {
            "id": ticket.category.id,
            "name": ticket.category.name,
        },
        "category_source": ticket.category_source,
        "classification_score": ticket.classification_score,
        "classification_reason": ticket.classification_reason,
        "classified_at": ticket.classified_at.isoformat(timespec="seconds") + "Z"
        if ticket.classified_at
        else None,
        "team": (
            {"id": ticket.team.id, "name": ticket.team.name}
            if ticket.team
            else None
        ),
        "assigned_technician": (
            {
                "id": ticket.assigned_technician.id,
                "name": ticket.assigned_technician.name,
                "email": ticket.assigned_technician.email,
            }
            if ticket.assigned_technician
            else None
        ),
        "assignment_state": ticket.assignment_state,
        "requester": {
            "id": ticket.requester.id,
            "name": ticket.requester.name,
            "email": ticket.requester.email,
        },
        "sla_deadline": ticket.sla_deadline.isoformat(timespec="seconds") + "Z"
        if ticket.sla_deadline
        else None,
        "first_response_at": ticket.first_response_at.isoformat(timespec="seconds") + "Z"
        if ticket.first_response_at
        else None,
        "resolved_at": ticket.resolved_at.isoformat(timespec="seconds") + "Z"
        if ticket.resolved_at
        else None,
        "closed_at": ticket.closed_at.isoformat(timespec="seconds") + "Z"
        if ticket.closed_at
        else None,
        "created_at": ticket.created_at.isoformat(timespec="seconds") + "Z",
        "updated_at": ticket.updated_at.isoformat(timespec="seconds") + "Z",
        "is_open": ticket.is_open,
    }

    if include_thread:
        data["comments"] = [
            comment_to_dict(c) for c in visible_comments(ticket, viewer)
        ]
        data["status_history"] = [
            status_event_to_dict(e) for e in sorted(ticket.status_history, key=lambda e: e.created_at)
        ]

    return data



def list_tickets(
    user,
    *,
    status=None,
    priority=None,
    category=None,
    q=None,
    page=1,
    per_page=20,
):
    """Return a paginated, scoped, filtered ticket query result."""
    from backend.app.models import Ticket as T

    query = T.query
    if user.role == "employee":
        query = query.filter(T.requester_id == user.id)
    if user.role == "technician":
        query = query.filter(T.assigned_technician_id == user.id)
    if status:
        if status not in STATUSES:
            raise TicketError("validation_error", "Unknown status filter.", 422)
        query = query.filter(T.status == status)
    if priority:
        if priority not in PRIORITIES:
            raise TicketError("validation_error", "Unknown priority filter.", 422)
        query = query.filter(T.priority == priority)
    if category:
        category_row = Category.query.filter_by(name=category, is_active=True).first()
        if category_row is None:
            raise TicketError("validation_error", "Unknown category filter.", 422)
        query = query.filter(T.category_id == category_row.id)
    term = (q or "").strip()
    if term:
        pattern = f"%{term}%"
        query = query.filter(
            or_(
                T.ticket_number.like(pattern),
                T.short_description.like(pattern),
                T.detailed_description.like(pattern),
            )
        )
    page = max(int(page or 1), 1)
    per_page = min(max(int(per_page or 20), 1), 100)
    return query.order_by(T.created_at.desc(), T.id.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )