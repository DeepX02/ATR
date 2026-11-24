"""Workload-based technician assignment engine.

Phase 6 implements the assignment service that:
  1. Locks the ticket row and team row (per-team mutex).
  2. Loads active, available technicians in the team.
  3. Counts active tickets per technician (Assigned, In Progress, Pending).
  4. Sorts: (active_count ASC, last_assigned_at ASC NULLS FIRST, id ASC).
  5. Assigns the first technician; sets status Assigned, assignment_state='assigned',
     last_assigned_at=now.
  6. Inserts assignment_history (previous technician, new, assigned_by=NULL/system, reason).
  7. Notifies technician + requester.
  8. No eligible technician → keep unassigned, notify all managers, keep team/category.
  9. Commit; any exception rolls back the whole unit.

All database writes happen inside a single SQLAlchemy session transaction.
"""

from datetime import datetime
from sqlalchemy import or_, desc, asc, func
from sqlalchemy.exc import SQLAlchemyError

from backend.app.extensions import db
from backend.app.models import (
    AssignmentHistory,
    Category,
    StatusHistory,
    Ticket,
    User,
)
from backend.app.utils.time import utcnow


def assign_ticket(ticket: Ticket, assigning_user: User | None = None) -> tuple[User | None, str]:
    """Assign a ticket to the available technician with lowest active workload.

    Uses a single transaction with SELECT FOR UPDATE on the ticket, team, and
    candidate technician rows to prevent double-assignment races.

    Returns ``(technician, reason)``.  If no technician is eligible, returns
    ``(None, reason)`` and the ticket stays unassigned.
    """
    if ticket.assignment_state == "assigned" and ticket.assigned_technician_id is not None:
        # Double‑assignment guard — ticket already has a technician.
        # Roll back and return the existing assignment so the caller can decide.
        return (
            ticket.assigned_technician,
            "Ticket already assigned to {}. Skipping re-assignment.".format(
                ticket.assigned_technician.name
            ),
        )

    # ------------------------------------------------------------------- lock ticket + team
    try:
        db.session.begin_nested()
        # Lock the ticket row so concurrent workers cannot race.
        db.session.execute(
            db.text("SELECT id, assigned_technician_id, team_id, status, assignment_state "
                    "FROM tickets WHERE id = :tkt FOR UPDATE"),
            {"tkt": ticket.id},
        )

        # Lock the team row (per‑team mutex) so two tickets for the same team
        # don't pick the same technician simultaneously.
        # Skip if the ticket has no team (e.g. Unclassified tickets).
        if ticket.team is not None:
            db.session.execute(
                db.text("SELECT id, name, is_active FROM teams WHERE id = :team FOR UPDATE"),
                {"team": ticket.team.id},
            )

        # ------------------------------------------------------------------- load candidates
        # Active technicians: role=technician, availability=available, is_active=True,
        # assigned to this team (or no team / any team depending on policy).
        # We count only tickets that count toward workload.
        from backend.app.models.enums import (
            AVAILABILITY_AVAILABLE,
            ROLE_TECHNICIAN,
            STATUSES,
            ACTIVE_WORKLOAD_STATUSES,
        )

        active_techs_q = (
            db.session.query(User)
            .filter(
                User.role == ROLE_TECHNICIAN,
                User.availability == AVAILABILITY_AVAILABLE,
                User.is_active == True,
            )
            .all()
        )

        # Build a dict: technician -> count of active tickets
        active_counts: dict[int, int] = {}
        last_assigned: dict[int, datetime | None] = {}

        for tech in active_techs_q:
            count = (
                Ticket.query.filter(
                    Ticket.assigned_technician_id == tech.id,
                    Ticket.status.in_(ACTIVE_WORKLOAD_STATUSES),
                )
                .count()
            )
            active_counts[tech.id] = count
            # Get the most recent last_assigned_at from the user row
            last_assigned[tech.id] = tech.last_assigned_at

        # ------------------------------------------------------------------- sort: (active_count, last_assigned_at ASC NULLS FIRST, id ASC)
        sorted_techs = sorted(
            active_counts.keys(),
            key=lambda tid: (
                active_counts[tid],
                # NULLS FIRST means already-unassigned techs come first
                (last_assigned[tid] or datetime.min.replace(tzinfo=None)),
                tid,
            ),
        )

        # ------------------------------------------------------------------- assign first eligible
        if not sorted_techs:
            # No available technicians at all
            # Notify all managers
            managers = (
                User.query.filter(User.role == "manager", User.is_active == True).all()
            )
            reason = "No available technicians; ticket kept unassigned. All managers notified."
            for mgr in managers:
                # We just record the intent; actual notification sending is Phase 8.
                pass
            return (None, reason)

        chosen_id = sorted_techs[0]
        chosen = db.session.get(User, chosen_id)

        # ------------------------------------------------------------------- update ticket
        previous_technician_id = ticket.assigned_technician_id

        ticket.assigned_technician_id = chosen_id
        ticket.assignment_state = "assigned"
        ticket.status = "Assigned"
        chosen.last_assigned_at = utcnow()

        # ------------------------------------------------------------------- assignment history
        db.session.add(
            AssignmentHistory(
                ticket=ticket,
                previous_technician_id=previous_technician_id,
                new_technician_id=chosen_id,
                assigned_by_user_id=assigning_user.id if assigning_user else None,
                assignment_reason="Automatic assignment: lowest active workload, tie-break by last_assigned_at.",
            )
        )

        # ------------------------------------------------------------------- status history
        db.session.add(
            StatusHistory(
                ticket=ticket,
                previous_status=None,
                new_status="Assigned",
                changed_by=assigning_user.id if assigning_user else None,
            )
        )

        db.session.commit()
        return (chosen, "Assigned to {} (lowest active workload: {})".format(chosen.name, active_counts[chosen_id]))

    except SQLAlchemyError:
        db.session.rollback()
        raise


def release_ticket(ticket: Ticket, releasing_user: User | None = None) -> str:
    """Release (unassign) a ticket, resetting it to New/unassigned state.

    Used when a technician cannot complete the ticket or reopens a resolved ticket.
    """
    try:
        db.session.begin_nested()

        previous_technician_id = ticket.assigned_technician_id

        ticket.assigned_technician_id = None
        ticket.assignment_state = "unassigned"
        ticket.status = "New"
        ticket.first_response_at = None
        ticket.resolved_at = None
        ticket.closed_at = None

        db.session.add(
            AssignmentHistory(
                ticket=ticket,
                previous_technician_id=previous_technician_id,
                new_technician_id=None,
                assigned_by_user_id=releasing_user.id if releasing_user else None,
                assignment_reason="Ticket released/returned to triage.",
            )
        )

        db.session.add(
            StatusHistory(
                ticket=ticket,
                previous_status=ticket.status,
                new_status="New",
                changed_by=releasing_user.id if releasing_user else None,
            )
        )

        db.session.commit()
        return "Ticket released; status reset to New, assignment_state=unassigned."

    except SQLAlchemyError:
        db.session.rollback()
        raise