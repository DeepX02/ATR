"""In-app notifications."""

from backend.app.extensions import db

from backend.app.utils.time import utcnow


class Notification(db.Model):
    __tablename__ = "notifications"
    __table_args__ = (
        db.Index("ix_notifications_recipient_read", "recipient_id", "is_read", "created_at"),
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    recipient_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ticket_id = db.Column(
        db.BigInteger,
        db.ForeignKey("tickets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    type = db.Column(db.String(40), nullable=False, default="info")
    message = db.Column(db.String(500), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    recipient = db.relationship("User", back_populates="notifications")
    ticket = db.relationship("Ticket", back_populates="notifications")
