"""Demo data for development and viva demonstrations.

All records created here are explicitly demonstration data. Passwords are
development-only and must never be used outside a local demo environment.
"""

import secrets
from datetime import timedelta

from .extensions import db
from .models import (
    AssignmentHistory,
    Category,
    Notification,
    RoutingHistory,
    RoutingRule,
    SlaConfig,
    StatusHistory,
    Team,
    Ticket,
    TicketComment,
    User,
)
from .utils.time import utcnow

DEMO_MANAGER = ("manager@helpdesk.local", "Manager@123")
DEMO_EMPLOYEES = [
    ("rahul@helpdesk.local", "Employee@123"),
    ("sneha@helpdesk.local", "Employee@123"),
    ("arjun@helpdesk.local", "Employee@123"),
]
DEMO_TECHNICIANS = [
    ("karthik@helpdesk.local", "Technician@123"),
    ("divya@helpdesk.local", "Technician@123"),
    ("sandeep@helpdesk.local", "Technician@123"),
    ("nisha@helpdesk.local", "Technician@123"),
    ("vikram@helpdesk.local", "Technician@123"),
    ("pooja@helpdesk.local", "Technician@123"),
    ("amit@helpdesk.local", "Technician@123"),
    ("ritu@helpdesk.local", "Technician@123"),
]

SLA_HOURS = {"Critical": 4, "High": 8, "Medium": 24, "Low": 72}
RESPONSE_HOURS = {"Critical": 1, "High": 2, "Medium": 4, "Low": 8}


def _team(name, description):
    return Team(name=name, description=description)


def _category(name, description):
    return Category(name=name, description=description)


def _user(name, email, role, password, team=None, availability="available"):
    user = User(name=name, email=email, role=role, availability=availability)
    user.set_password(password)
    user.team = team
    return user


def seed_demo_data() -> bool:
    """Insert the demonstration dataset.

    Returns True when data was created, False when it already exists.
    Raises RuntimeError instead of mixing demo data into a non-empty database.
    """
    if User.query.filter_by(email=DEMO_MANAGER[0]).first():
        return False

    if Team.query.count() or User.query.count() or Ticket.query.count():
        raise RuntimeError(
            "Database already contains data but no demo manager. "
            "Refusing to mix seed data with existing records."
        )

    now = utcnow()

    # ---------------------------------------------------------------- teams
    teams = {
        "network": _team("Network Team", "Wi-Fi, VPN, DNS, routing and internal connectivity."),
        "hardware": _team("Hardware Team", "Laptops, desktops, monitors, printers and peripherals."),
        "application": _team("Application Support Team", "Business applications, logins, installs and crashes."),
        "service_desk": _team("Service Desk", "Manual triage queue for unclassified incidents."),
    }
    db.session.add_all(teams.values())

    # ------------------------------------------------------------ categories
    categories = {
        "Network": _category("Network", "Connectivity, Wi-Fi, VPN, DNS and network access."),
        "Hardware": _category("Hardware", "Physical devices, peripherals and hardware faults."),
        "Application": _category("Application", "Software crashes, installs and application logins."),
        "Unclassified": _category("Unclassified", "Could not be classified automatically; needs triage."),
    }
    db.session.add_all(categories.values())

    # -------------------------------------------------------------- SLA rules
    for priority, resolution in SLA_HOURS.items():
        db.session.add(
            SlaConfig(
                priority=priority,
                response_hours=RESPONSE_HOURS[priority],
                resolution_hours=resolution,
            )
        )

    db.session.flush()

    # ------------------------------------------------------------------ users
    manager = _user("Ananya Rao", DEMO_MANAGER[0], "manager", DEMO_MANAGER[1], teams["service_desk"])
    employees = {
        "rahul": _user("Rahul Verma", DEMO_EMPLOYEES[0][0], "employee", DEMO_EMPLOYEES[0][1]),
        "sneha": _user("Sneha Iyer", DEMO_EMPLOYEES[1][0], "employee", DEMO_EMPLOYEES[1][1]),
        "arjun": _user("Arjun Mehta", DEMO_EMPLOYEES[2][0], "employee", DEMO_EMPLOYEES[2][1]),
    }
    technicians = {
        "karthik": _user("Karthik Nair", DEMO_TECHNICIANS[0][0], "technician", DEMO_TECHNICIANS[0][1], teams["network"]),
        "divya": _user(
            "Divya Menon", DEMO_TECHNICIANS[1][0], "technician", DEMO_TECHNICIANS[1][1],
            teams["network"], availability="unavailable",
        ),
        "sandeep": _user("Sandeep Rao", DEMO_TECHNICIANS[2][0], "technician", DEMO_TECHNICIANS[2][1], teams["hardware"]),
        "nisha": _user("Nisha Patel", DEMO_TECHNICIANS[3][0], "technician", DEMO_TECHNICIANS[3][1], teams["hardware"]),
        "vikram": _user("Vikram Singh", DEMO_TECHNICIANS[4][0], "technician", DEMO_TECHNICIANS[4][1], teams["application"]),
        "pooja": _user("Pooja Desai", DEMO_TECHNICIANS[5][0], "technician", DEMO_TECHNICIANS[5][1], teams["application"]),
        "amit": _user("Amit Joshi", DEMO_TECHNICIANS[6][0], "technician", DEMO_TECHNICIANS[6][1], teams["service_desk"]),
        "ritu": _user("Ritu Kapoor", DEMO_TECHNICIANS[7][0], "technician", DEMO_TECHNICIANS[7][1], teams["service_desk"]),
    }
    db.session.add_all([manager, *employees.values(), *technicians.values()])

    # ---------------------------------------------------------- routing rules
    routing = {
        "Network": teams["network"],
        "Hardware": teams["hardware"],
        "Application": teams["application"],
        "Unclassified": teams["service_desk"],
    }
    for category_name, team in routing.items():
        db.session.add(
            RoutingRule(category=categories[category_name], team=team, is_active=True)
        )

    db.session.flush()

    # ---------------------------------------------------------------- tickets
    specs = [
        {
            "key": "wifi",
            "requester": "rahul",
            "category": "Network",
            "team": "network",
            "tech": "karthik",
            "priority": "High",
            "status": "In Progress",
            "created_minutes_ago": 360,
            "first_response_minutes": 30,
            "short": "Wi-Fi keeps disconnecting on the 3rd floor",
            "detailed": "My laptop loses the Wi-Fi connection every few minutes on the 3rd floor. "
                        "Reconnecting works briefly, then it drops again. Other colleagues nearby report the same issue.",
            "score": 6,
            "reason": "Matched network keywords: wi-fi, connection",
        },
        {
            "key": "vpn",
            "requester": "sneha",
            "category": "Network",
            "team": "network",
            "tech": "divya",
            "priority": "Critical",
            "status": "Assigned",
            "created_minutes_ago": 120,
            "short": "VPN gateway unreachable for remote staff",
            "detailed": "Remote team members cannot connect to the VPN since this morning. "
                        "The client reports a gateway timeout and internal systems are unreachable.",
            "score": 7,
            "reason": "Matched network keywords: vpn, gateway, timeout",
        },
        {
            "key": "dns",
            "requester": "arjun",
            "category": "Network",
            "team": "network",
            "tech": "karthik",
            "priority": "Medium",
            "status": "Resolved",
            "created_minutes_ago": 2880,
            "first_response_minutes": 60,
            "resolved_after_minutes": 1800,
            "short": "DNS lookup failing for internal sites",
            "detailed": "Internal sites are not resolving by name, but pinging the server IP works. "
                        "This started after the network maintenance window.",
            "score": 5,
            "reason": "Matched network keywords: dns, ip",
            "comments": [
                {"author": "karthik", "minutes_after": 90, "internal": False,
                 "body": "The internal DNS forwarder had stale records. Cleared the cache and corrected the forwarders."},
            ],
        },
        {
            "key": "packet_loss",
            "requester": "rahul",
            "category": "Network",
            "team": "network",
            "tech": "divya",
            "priority": "Low",
            "status": "Closed",
            "created_minutes_ago": 7200,
            "first_response_minutes": 120,
            "resolved_after_minutes": 2400,
            "closed_after_minutes": 2880,
            "short": "Intermittent packet loss in meeting room",
            "detailed": "Video calls drop in the small meeting room. A ping test shows occasional packet loss.",
            "score": 4,
            "reason": "Matched network keywords: packet loss, connection",
        },
        {
            "key": "screen",
            "requester": "sneha",
            "category": "Hardware",
            "team": "hardware",
            "tech": "sandeep",
            "priority": "High",
            "status": "Assigned",
            "created_minutes_ago": 240,
            "short": "Laptop screen flickering after login",
            "detailed": "The laptop display flickers constantly after signing in. An external monitor works normally.",
            "score": 6,
            "reason": "Matched hardware keywords: screen, flickering, laptop",
        },
        {
            "key": "printer",
            "requester": "arjun",
            "category": "Hardware",
            "team": "hardware",
            "tech": "nisha",
            "priority": "Medium",
            "status": "Pending",
            "created_minutes_ago": 1200,
            "first_response_minutes": 45,
            "short": "Printer not responding after toner change",
            "detailed": "The shared printer stopped responding after the toner cartridge was replaced. "
                        "It shows online but jobs stay in the queue.",
            "score": 5,
            "reason": "Matched hardware keywords: printer, toner",
            "comments": [
                {"author": "nisha", "minutes_after": 60, "internal": True,
                 "body": "Replaced cartridge again and reseated the fuser. Waiting for a spare maintenance kit."},
            ],
        },
        {
            "key": "desktop",
            "requester": "rahul",
            "category": "Hardware",
            "team": "hardware",
            "tech": "sandeep",
            "priority": "Critical",
            "status": "In Progress",
            "created_minutes_ago": 180,
            "first_response_minutes": 20,
            "short": "Office desktop not powering on",
            "detailed": "The desktop in room 204 does not power on at all. No fan noise and no display output.",
            "score": 6,
            "reason": "Matched hardware keywords: desktop, power",
        },
        {
            "key": "mouse",
            "requester": "sneha",
            "category": "Hardware",
            "team": "hardware",
            "tech": "nisha",
            "priority": "Low",
            "status": "Closed",
            "created_minutes_ago": 10080,
            "first_response_minutes": 240,
            "resolved_after_minutes": 1200,
            "closed_after_minutes": 1440,
            "short": "Mouse double-clicking randomly",
            "detailed": "The mouse registers double clicks from single clicks, which makes selecting text difficult.",
            "score": 4,
            "reason": "Matched hardware keywords: mouse, clicking",
        },
        {
            "key": "payroll",
            "requester": "arjun",
            "category": "Application",
            "team": "application",
            "tech": "vikram",
            "priority": "Critical",
            "status": "In Progress",
            "created_minutes_ago": 60,
            "first_response_minutes": 10,
            "short": "Payroll application crashes on login",
            "detailed": "The payroll application closes immediately after entering credentials. "
                        "It started after last night's update and affects the finance team.",
            "score": 6,
            "reason": "Matched application keywords: application, crashes, login",
        },
        {
            "key": "outlook",
            "requester": "rahul",
            "category": "Application",
            "team": "application",
            "tech": "pooja",
            "priority": "High",
            "status": "Resolved",
            "created_minutes_ago": 4320,
            "first_response_minutes": 30,
            "resolved_after_minutes": 600,
            "short": "Outlook crashes whenever I open an email",
            "detailed": "Microsoft Outlook closes without an error whenever an email is opened. "
                        "Webmail works, so the mailbox itself is reachable.",
            "score": 7,
            "reason": "Matched application keywords: outlook, crashes, email",
            "comments": [
                {"author": "pooja", "minutes_after": 120, "internal": False,
                 "body": "Corrupted Outlook profile. Recreated the profile and re-indexed the mailbox."},
            ],
        },
        {
            "key": "install",
            "requester": "sneha",
            "category": "Application",
            "team": "application",
            "tech": "vikram",
            "priority": "Medium",
            "status": "Closed",
            "created_minutes_ago": 8640,
            "first_response_minutes": 90,
            "resolved_after_minutes": 1200,
            "closed_after_minutes": 1800,
            "short": "Software installation blocked by policy",
            "detailed": "Installing the reporting tool fails with a policy error. The installer was approved by the manager.",
            "score": 5,
            "reason": "Matched application keywords: software, installation",
            "source": "employee",
        },
        {
            "key": "unclassified_1",
            "requester": "rahul",
            "category": "Unclassified",
            "team": "service_desk",
            "tech": None,
            "priority": "High",
            "status": "New",
            "created_minutes_ago": 30,
            "short": "My computer is not working properly",
            "detailed": "Something is wrong with my system and I am not sure what. Please help.",
            "score": 0,
            "reason": "No category keywords matched; sent to manual triage.",
        },
        {
            "key": "unclassified_2",
            "requester": "arjun",
            "category": "Unclassified",
            "team": "service_desk",
            "tech": None,
            "priority": "Medium",
            "status": "New",
            "created_minutes_ago": 300,
            "short": "Something is wrong with my system",
            "detailed": "It was working yesterday and now it behaves strangely. I cannot explain the exact error.",
            "score": 0,
            "reason": "No category keywords matched; sent to manual triage.",
        },
        {
            "key": "shared_drive",
            "requester": "sneha",
            "category": "Application",
            "team": "application",
            "tech": "pooja",
            "priority": "Medium",
            "status": "Assigned",
            "created_minutes_ago": 1200,
            "short": "Shared drive application login failure",
            "detailed": "The document management application rejects my login even though the domain password works.",
            "score": 5,
            "reason": "Matched application keywords: application, login",
        },
        {
            "key": "file_share",
            "requester": "arjun",
            "category": "Network",
            "team": "network",
            "tech": "karthik",
            "priority": "Medium",
            "status": "Assigned",
            "created_minutes_ago": 480,
            "short": "Cannot access internal network share",
            "detailed": "The finance share is unreachable from my laptop. The network icon shows connected.",
            "score": 4,
            "reason": "Matched network keywords: network, unreachable",
        },
    ]

    tickets = {}
    for spec in specs:
        requester = employees[spec["requester"]]
        category = categories[spec["category"]]
        team = teams[spec["team"]]
        technician = technicians[spec["tech"]] if spec.get("tech") else None
        created = now - timedelta(minutes=spec["created_minutes_ago"])

        first_response = None
        if spec.get("first_response_minutes"):
            first_response = created + timedelta(minutes=spec["first_response_minutes"])
        resolved_at = None
        if spec.get("resolved_after_minutes"):
            resolved_at = created + timedelta(minutes=spec["resolved_after_minutes"])
        closed_at = None
        if spec.get("closed_after_minutes"):
            closed_at = created + timedelta(minutes=spec["closed_after_minutes"])

        deadline = created + timedelta(hours=SLA_HOURS[spec["priority"]])

        last_event = closed_at or resolved_at or first_response or created

        ticket = Ticket(
            # Temporary unique value: the readable number is set right after
            # flush() using the auto-increment id, still inside this transaction.
            ticket_number=f"TMP{secrets.token_hex(4)}",
            requester=requester,
            short_description=spec["short"],
            detailed_description=spec["detailed"],
            category=category,
            category_source=spec.get("source", "auto"),
            classification_score=spec["score"],
            classification_reason=spec["reason"],
            classified_at=created,
            priority=spec["priority"],
            status=spec["status"],
            team=team,
            assigned_technician=technician,
            assignment_state="assigned" if technician else "unassigned",
            sla_deadline=deadline,
            first_response_at=first_response,
            resolved_at=resolved_at,
            closed_at=closed_at,
            created_at=created,
            updated_at=last_event,
        )
        db.session.add(ticket)
        db.session.flush()
        ticket.ticket_number = f"INC{ticket.id:06d}"
        tickets[spec["key"]] = ticket

        db.session.add(
            RoutingHistory(
                ticket=ticket,
                previous_team=None,
                new_team=team,
                routed_by_user=None,
                reason=f"Category '{category.name}' routed to {team.name}",
                created_at=created,
            )
        )
        db.session.add(
            StatusHistory(
                ticket=ticket,
                previous_status=None,
                new_status="New",
                changed_by=requester.id,
                created_at=created,
            )
        )

        if technician:
            assigned_at = created + timedelta(minutes=5)
            db.session.add(
                AssignmentHistory(
                    ticket=ticket,
                    previous_technician=None,
                    new_technician=technician,
                    assigned_by_user=None,
                    assignment_reason=(
                        f"Automatic assignment: lowest active workload in {team.name}"
                    ),
                    created_at=assigned_at,
                )
            )
            db.session.add(
                StatusHistory(
                    ticket=ticket,
                    previous_status="New",
                    new_status="Assigned",
                    changed_by=None,
                    created_at=assigned_at,
                )
            )
            technician.last_assigned_at = max(
                technician.last_assigned_at or assigned_at, assigned_at
            )

        if spec["status"] in ("In Progress", "Pending", "Resolved", "Closed"):
            db.session.add(
                StatusHistory(
                    ticket=ticket,
                    previous_status="Assigned",
                    new_status="In Progress",
                    changed_by=technician.id,
                    created_at=first_response or created + timedelta(minutes=30),
                )
            )

        if spec["status"] == "Pending":
            db.session.add(
                StatusHistory(
                    ticket=ticket,
                    previous_status="In Progress",
                    new_status="Pending",
                    changed_by=technician.id,
                    created_at=last_event,
                )
            )

        if spec["status"] in ("Resolved", "Closed"):
            db.session.add(
                StatusHistory(
                    ticket=ticket,
                    previous_status="In Progress",
                    new_status="Resolved",
                    changed_by=technician.id,
                    created_at=resolved_at,
                )
            )

        if spec["status"] == "Closed":
            db.session.add(
                StatusHistory(
                    ticket=ticket,
                    previous_status="Resolved",
                    new_status="Closed",
                    changed_by=manager.id,
                    created_at=closed_at,
                )
            )

        for comment in spec.get("comments", []):
            author = employees.get(comment["author"]) or technicians.get(comment["author"]) or manager
            db.session.add(
                TicketComment(
                    ticket=ticket,
                    user=author,
                    body=comment["body"],
                    is_internal=comment["internal"],
                    created_at=created + timedelta(minutes=comment["minutes_after"]),
                )
            )

        # Breach bookkeeping for already-resolved tickets.
        if resolved_at and resolved_at > deadline:
            ticket.sla_breach_notified_at = deadline + timedelta(minutes=5)
            db.session.add(
                Notification(
                    recipient=manager,
                    ticket=ticket,
                    type="sla_breach",
                    message=f"SLA breached: {ticket.ticket_number} was resolved after its {spec['priority']} deadline.",
                    is_read=False,
                    created_at=deadline + timedelta(minutes=5),
                )
            )

    db.session.flush()

    # ----------------------------------------------------------- notifications
    tech_messages = {
        "wifi": ("karthik", "New ticket INC{t} assigned to you: Wi-Fi keeps disconnecting.", True),
        "vpn": ("divya", "Critical ticket INC{t} assigned to you: VPN gateway unreachable.", False),
        "screen": ("sandeep", "New ticket INC{t} assigned to you: laptop screen flickering.", False),
        "printer": ("nisha", "Ticket INC{t} is pending on a spare maintenance kit.", True),
        "desktop": ("sandeep", "Critical ticket INC{t} assigned to you: desktop not powering on.", False),
        "payroll": ("vikram", "Critical ticket INC{t} assigned to you: payroll application crashes.", False),
        "shared_drive": ("pooja", "New ticket INC{t} assigned to you: shared drive login failure.", False),
        "file_share": ("karthik", "New ticket INC{t} assigned to you: internal share unreachable.", False),
    }
    for key, (tech_key, template, is_read) in tech_messages.items():
        ticket = tickets[key]
        db.session.add(
            Notification(
                recipient=technicians[tech_key],
                ticket=ticket,
                type="assignment",
                message=template.format(t=ticket.ticket_number),
                is_read=is_read,
                created_at=ticket.created_at + timedelta(minutes=5),
            )
        )

    for key in ("unclassified_1", "unclassified_2"):
        ticket = tickets[key]
        db.session.add(
            Notification(
                recipient=manager,
                ticket=ticket,
                type="unassigned",
                message=f"{ticket.ticket_number} is unclassified and waiting in manual triage.",
                is_read=False,
                created_at=ticket.created_at + timedelta(minutes=1),
            )
        )

    for key, message in {
        "vpn": "Critical ticket INC{t} requires manager attention.",
        "desktop": "Critical ticket INC{t} requires manager attention.",
        "payroll": "Critical ticket INC{t} requires manager attention.",
    }.items():
        ticket = tickets[key]
        db.session.add(
            Notification(
                recipient=manager,
                ticket=ticket,
                type="critical",
                message=message.format(t=ticket.ticket_number),
                is_read=False,
                created_at=ticket.created_at + timedelta(minutes=2),
            )
        )

    for key, template in {
        "dns": "Your ticket INC{t} has been resolved.",
        "outlook": "Your ticket INC{t} has been resolved.",
        "wifi": "Your ticket INC{t} is now in progress.",
    }.items():
        ticket = tickets[key]
        db.session.add(
            Notification(
                recipient=ticket.requester,
                ticket=ticket,
                type="status_change",
                message=template.format(t=ticket.ticket_number),
                is_read=key == "dns",
                created_at=(ticket.resolved_at or ticket.first_response_at or ticket.created_at),
            )
        )

    db.session.commit()
    return True


def demo_account_list():
    """Return (email, password, role) tuples for README/demo output."""
    rows = [(DEMO_MANAGER[0], DEMO_MANAGER[1], "manager")]
    rows += [(email, password, "employee") for email, password in DEMO_EMPLOYEES]
    rows += [(email, password, "technician") for email, password in DEMO_TECHNICIANS]
    return rows
