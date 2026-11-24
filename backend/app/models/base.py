"""Shared model helpers."""

from backend.app.extensions import db
from backend.app.utils.time import utcnow


class TimestampMixin:
    """Adds naive-UTC created/updated timestamps to a model."""

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )
