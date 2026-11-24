"""Tickets and their current assignment/classification state."""

from backend.app.extensions import db

from .base import TimestampMixin
from .enums import (
    ACTIVE_WORKLOAD_STATUSES,
    ASSIGNMENT_STATES,
    ASSIGNMENT_UNASSIGNED,
    CATEGORY_SOURCES,
    OPEN_STATUSES,
    PRIORITIES,
    PRIORITY_MEDIUM,
    STATUSES,
    STATUS_NEW,
)


class Ticket(TimestampMixin, db.Model):
    __tablename__ = "tickets"
    __table_args__ = (
        db.Index("ix_tickets_status_priority", "status", "priority"),
        db.Index("ix_tickets_team_status", "team_id", "status"),
        db.Index("ix_tickets_technician_status", "assigned_technician_id", "status"),
        db.Index("ix_tickets_sla_deadline", "sla_deadline"),
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    ticket_number = db.Column(db.String(12), nullable=False, unique=True, index=True)

    requester_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    short_description = db.Column(db.String(255), nullable=False)
    detailed_description = db.Column(db.Text, nullable=False)
    additional_info = db.Column(db.Text, nullable=True)

    # Classification result
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    category_source = db.Column(
        db.Enum(*CATEGORY_SOURCES, name="category_source"),
        nullable=False,
        default="auto",
    )
    classification_score = db.Column(db.Integer, nullable=False, default=0)
    classification_reason = db.Column(db.String(500), nullable=True)
    classified_at = db.Column(db.DateTime, nullable=True)

    priority = db.Column(
        db.Enum(*PRIORITIES, name="ticket_priority"),
        nullable=False,
        default=PRIORITY_MEDIUM,
        index=True,
    )
    status = db.Column(
        db.Enum(*STATUSES, name="ticket_status"),
        nullable=False,
        default=STATUS_NEW,
        index=True,
    )

    # Routing + assignment
    team_id = db.Column(
        db.Integer,
        db.ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_technician_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assignment_state = db.Column(
        db.Enum(*ASSIGNMENT_STATES, name="ticket_assignment_state"),
        nullable=False,
        default=ASSIGNMENT_UNASSIGNED,
        index=True,
    )

    # SLA tracking
    sla_deadline = db.Column(db.DateTime, nullable=True)
    first_response_at = db.Column(db.DateTime, nullable=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)
    sla_breach_notified_at = db.Column(db.DateTime, nullable=True)

    # Relationships
    requester = db.relationship(
        "User",
        foreign_keys=[requester_id],
        back_populates="requested_tickets",
    )
    assigned_technician = db.relationship(
        "User",
        foreign_keys=[assigned_technician_id],
        back_populates="assigned_tickets",
    )
    category = db.relationship("Category", back_populates="tickets")
    team = db.relationship("Team", back_populates="tickets")

    comments = db.relationship(
        "TicketComment",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="TicketComment.created_at",
        lazy="select",
    )
    status_history = db.relationship(
        "StatusHistory",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="StatusHistory.created_at",
        lazy="select",
    )
    priority_history = db.relationship(
        "PriorityHistory",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="PriorityHistory.created_at",
        lazy="select",
    )
    assignment_history = db.relationship(
        "AssignmentHistory",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="AssignmentHistory.created_at",
        lazy="select",
    )
    routing_history = db.relationship(
        "RoutingHistory",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="RoutingHistory.created_at",
        lazy="select",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="ticket",
        lazy="select",
    )

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_STATUSES

    @property
    def counts_towards_workload(self) -> bool:
        return self.status in ACTIVE_WORKLOAD_STATUSES

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Ticket {self.ticket_number} {self.status}>"
