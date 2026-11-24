"""Users: employees, technicians and managers in one identity table."""

from werkzeug.security import check_password_hash, generate_password_hash

from backend.app.extensions import db

from .base import TimestampMixin
from .enums import (
    AVAILABILITY_AVAILABLE,
    AVAILABILITIES,
    ROLE_EMPLOYEE,
    ROLE_MANAGER,
    ROLE_TECHNICIAN,
    ROLES,
)


class User(TimestampMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (
        db.Index("ix_users_role_team_availability", "role", "team_id", "availability"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(190), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum(*ROLES, name="user_role"), nullable=False, index=True)
    team_id = db.Column(
        db.Integer,
        db.ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    availability = db.Column(
        db.Enum(*AVAILABILITIES, name="user_availability"),
        nullable=False,
        default=AVAILABILITY_AVAILABLE,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    last_assigned_at = db.Column(db.DateTime, nullable=True)

    team = db.relationship("Team", back_populates="users")

    requested_tickets = db.relationship(
        "Ticket",
        foreign_keys="Ticket.requester_id",
        back_populates="requester",
        lazy="select",
    )
    assigned_tickets = db.relationship(
        "Ticket",
        foreign_keys="Ticket.assigned_technician_id",
        back_populates="assigned_technician",
        lazy="select",
    )
    comments = db.relationship("TicketComment", back_populates="user", lazy="select")
    notifications = db.relationship(
        "Notification",
        back_populates="recipient",
        lazy="select",
        cascade="all, delete-orphan",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password, method="scrypt")

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_employee(self) -> bool:
        return self.role == ROLE_EMPLOYEE

    @property
    def is_technician(self) -> bool:
        return self.role == ROLE_TECHNICIAN

    @property
    def is_manager(self) -> bool:
        return self.role == ROLE_MANAGER

    @property
    def is_available(self) -> bool:
        return self.availability == AVAILABILITY_AVAILABLE

    def to_dict(self) -> dict:
        """Safe public representation; never includes the password hash."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "availability": self.availability,
            "is_active": self.is_active,
            "team": (
                {"id": self.team.id, "name": self.team.name} if self.team else None
            ),
        }

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<User {self.id} {self.email} ({self.role})>"
