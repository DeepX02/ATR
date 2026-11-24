"""Ticket routing: map a category to its support team and log the decision.

Phase 4 uses this for tickets created by employees. Phase 5 adds the local
classifier in front of it, but the routing rule lookup itself is already real.
"""

from backend.app.extensions import db
from backend.app.models import RoutingHistory, RoutingRule, Team
from backend.app.utils.time import utcnow

SERVICE_DESK_TEAM = "Service Desk"


class RoutingError(RuntimeError):
    """Raised when no destination team can be determined."""


def team_for_category(category) -> tuple[Team, str]:
    """Return ``(team, reason)`` for a category using the routing rules."""
    rule = RoutingRule.query.filter_by(category_id=category.id, is_active=True).first()

    if rule is not None and rule.team is not None and rule.team.is_active:
        return (
            rule.team,
            f"Routing rule applied: {category.name} \u2192 {rule.team.name}.",
        )

    fallback = Team.query.filter_by(name=SERVICE_DESK_TEAM, is_active=True).first()
    if fallback is None:
        raise RoutingError(
            "No active routing rule or Service Desk team is configured."
        )

    return (
        fallback,
        f"No active routing rule for {category.name}; sent to Service Desk triage.",
    )


def route_ticket(ticket, *, actor=None, reason: str | None = None) -> Team:
    """Set the ticket's team and write a routing-history row (no commit)."""
    previous_team = ticket.team
    team, default_reason = team_for_category(ticket.category)

    ticket.team = team
    db.session.add(
        RoutingHistory(
            ticket=ticket,
            previous_team=previous_team,
            new_team=team,
            routed_by_user=actor,
            reason=(reason or default_reason)[:255],
            created_at=utcnow(),
        )
    )
    return team
