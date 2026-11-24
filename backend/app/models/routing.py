"""Routing rules and routing audit history."""

from backend.app.extensions import db

from .base import TimestampMixin
from backend.app.utils.time import utcnow


class RoutingRule(TimestampMixin, db.Model):
    __tablename__ = "routing_rules"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("categories.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    team_id = db.Column(
        db.Integer,
        db.ForeignKey("teams.id", ondelete="RESTRICT"),
        nullable=False,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    category = db.relationship("Category", back_populates="routing_rule")
    team = db.relationship("Team", back_populates="routing_rules")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<RoutingRule {self.category_id} -> {self.team_id}>"


class RoutingHistory(db.Model):
    __tablename__ = "routing_history"

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    ticket_id = db.Column(
        db.BigInteger,
        db.ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_team_id = db.Column(
        db.Integer,
        db.ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
    )
    new_team_id = db.Column(
        db.Integer,
        db.ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
    )
    routed_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    ticket = db.relationship("Ticket", back_populates="routing_history")
    previous_team = db.relationship("Team", foreign_keys=[previous_team_id])
    new_team = db.relationship("Team", foreign_keys=[new_team_id])
    routed_by_user = db.relationship("User", foreign_keys=[routed_by_user_id])
