"""Ticket categories (Network, Hardware, Application, Unclassified)."""

from backend.app.extensions import db

from .base import TimestampMixin


class Category(TimestampMixin, db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    tickets = db.relationship("Ticket", back_populates="category", lazy="select")
    routing_rule = db.relationship(
        "RoutingRule",
        back_populates="category",
        uselist=False,
        lazy="select",
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Category {self.name}>"
