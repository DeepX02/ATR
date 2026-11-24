"""Time helpers.

The application stores all timestamps as *naive UTC* in MySQL. Rendering in
local time is a frontend concern. Keeping one convention avoids timezone drift
between MySQL and Python.
"""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Return the current UTC time without tzinfo (for MySQL DATETIME columns)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def format_utc(value: datetime | None, pattern: str = "%d %b %Y, %H:%M") -> str:
    """Render a naive-UTC datetime for templates, with an explicit UTC suffix."""
    if value is None:
        return "\u2014"
    return f"{value.strftime(pattern)} UTC"
