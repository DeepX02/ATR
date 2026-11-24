"""Technician assignment audit history."""

from backend.app.extensions import db

from backend.app.utils.time import utcnow


class AssignmentHistory(db.Model):
    __tablename__ = "assignment_history"

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    ticket_id = db.Column(
        db.BigInteger,
        db.ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_technician_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    new_technician_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_by_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assignment_reason = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    ticket = db.relationship("Ticket", back_populates="assignment_history")
    previous_technician = db.relationship(
        "User", foreign_keys=[previous_technician_id]
    )
    new_technician = db.relationship("User", foreign_keys=[new_technician_id])
    assigned_by_user = db.relationship("User", foreign_keys=[assigned_by_user_id])
