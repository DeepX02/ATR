"""Model package: importing this module registers every table with SQLAlchemy."""

from .assignment import AssignmentHistory
from .category import Category
from .comment import TicketComment
from .enums import (
    ACTIVE_WORKLOAD_STATUSES,
    ASSIGNMENT_STATES,
    CATEGORIES,
    CATEGORY_APPLICATION,
    CATEGORY_HARDWARE,
    CATEGORY_NETWORK,
    CATEGORY_SOURCES,
    CATEGORY_UNCLASSIFIED,
    OPEN_STATUSES,
    PRIORITIES,
    PRIORITY_RANK,
    ROLE_EMPLOYEE,
    ROLE_MANAGER,
    ROLE_TECHNICIAN,
    ROLES,
    STATUS_ASSIGNED,
    STATUS_CLOSED,
    STATUS_IN_PROGRESS,
    STATUS_NEW,
    STATUS_PENDING,
    STATUS_RESOLVED,
    STATUS_TRANSITIONS,
    STATUSES,
)
from .history import PriorityHistory, StatusHistory
from .notification import Notification
from .routing import RoutingHistory, RoutingRule
from .sla import SlaConfig
from .team import Team
from .ticket import Ticket
from .user import User

__all__ = [
    "AssignmentHistory",
    "Category",
    "Notification",
    "PriorityHistory",
    "RoutingHistory",
    "RoutingRule",
    "SlaConfig",
    "StatusHistory",
    "Team",
    "Ticket",
    "TicketComment",
    "User",
    "ACTIVE_WORKLOAD_STATUSES",
    "ASSIGNMENT_STATES",
    "CATEGORIES",
    "CATEGORY_APPLICATION",
    "CATEGORY_HARDWARE",
    "CATEGORY_NETWORK",
    "CATEGORY_SOURCES",
    "CATEGORY_UNCLASSIFIED",
    "OPEN_STATUSES",
    "PRIORITIES",
    "PRIORITY_RANK",
    "ROLES",
    "ROLE_EMPLOYEE",
    "ROLE_MANAGER",
    "ROLE_TECHNICIAN",
    "STATUSES",
    "STATUS_ASSIGNED",
    "STATUS_CLOSED",
    "STATUS_IN_PROGRESS",
    "STATUS_NEW",
    "STATUS_PENDING",
    "STATUS_RESOLVED",
    "STATUS_TRANSITIONS",
]
