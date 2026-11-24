"""Service level agreement configuration per priority."""

from backend.app.extensions import db

from .base import TimestampMixin
from .enums import PRIORITIES


class SlaConfig(TimestampMixin, db.Model):
    __tablename__ = "sla_config"

    id = db.Column(db.Integer, primary_key=True)
    priority = db.Column(
        db.Enum(*PRIORITIES, name="sla_priority"),
        nullable=False,
        unique=True,
    )
    response_hours = db.Column(db.Integer, nullable=False)
    resolution_hours = db.Column(db.Integer, nullable=False)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<SlaConfig {self.priority} resolve={self.resolution_hours}h>"
