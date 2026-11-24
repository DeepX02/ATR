"""SLA deadline calculation.

Phase 4 only needs the initial deadline when a ticket is created. Phase 8 adds
live status (`On Track` / `At Risk` / `Breached`) and the breach worker.
"""

from datetime import timedelta

from backend.app.models import SlaConfig
from backend.app.utils.time import utcnow


def deadline_for(priority: str, start=None):
    """Return the resolution deadline for a priority, or ``None`` if unconfigured."""
    config = SlaConfig.query.filter_by(priority=priority).first()
    if config is None:
        return None
    return (start or utcnow()) + timedelta(hours=config.resolution_hours)
