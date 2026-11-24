"""Support teams."""

from backend.app.extensions import db

from .base import TimestampMixin


class Team(TimestampMixin, db.Model):
    __tablename__ = "teams"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    users = db.relationship("User", back_populates="team", lazy="select")
    tickets = db.relationship("Ticket", back_populates="team", lazy="select")
    routing_rules = db.relationship("RoutingRule", back_populates="team", lazy="select")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Team {self.id} {self.name}>"
