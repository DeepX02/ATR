"""Status and priority audit histories."""

from backend.app.extensions import db

from .enums import PRIORITIES, STATUSES
from backend.app.utils.time import utcnow


class StatusHistory(db.Model):
    __tablename__ = "status_history"

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    ticket_id = db.Column(
        db.BigInteger,
        db.ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_status = db.Column(
        db.Enum(*STATUSES, name="history_previous_status"), nullable=True
    )
    new_status = db.Column(
        db.Enum(*STATUSES, name="history_new_status"), nullable=False
    )
    changed_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    ticket = db.relationship("Ticket", back_populates="status_history")
    changed_by_user = db.relationship("User", foreign_keys=[changed_by])


class PriorityHistory(db.Model):
    __tablename__ = "priority_history"

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    ticket_id = db.Column(
        db.BigInteger,
        db.ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_priority = db.Column(
        db.Enum(*PRIORITIES, name="history_previous_priority"), nullable=True
    )
    new_priority = db.Column(
        db.Enum(*PRIORITIES, name="history_new_priority"), nullable=False
    )
    changed_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    ticket = db.relationship("Ticket", back_populates="priority_history")
    changed_by_user = db.relationship("User", foreign_keys=[changed_by])
