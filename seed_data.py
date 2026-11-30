import pymysql
conn = pymysql.connect(host='127.0.0.1', port=3307, user='root', database='ticket_routing_test')
cur = conn.cursor()

SEED_DATE = '2026-11-24 20:05:45'

# Seed alembic_version
cur.execute("INSERT INTO `alembic_version` (`version_num`) VALUES ('9d4608209cb0')")

# Seed categories
categories = [
    (1, 'Network', 'Connectivity, Wi-Fi, VPN, DNS and network access', 1, SEED_DATE),
    (2, 'Hardware', 'Physical devices, peripherals and hardware faults', 1, SEED_DATE),
    (3, 'Application', 'Software crashes, installs and application logins', 1, SEED_DATE),
    (4, 'Unclassified', 'Could not be classified automatically; needs triage', 1, SEED_DATE),
]
for cat in categories:
    cur.execute("INSERT INTO `categories` (`id`, `name`, `description`, `is_active`, `created_at`) VALUES (%s, %s, %s, %s, %s)", cat)

# Seed teams
teams = [
    (1, 'Network Team', 'Wi-Fi, VPN, DNS, routing and internal connectivity', 1, SEED_DATE),
    (2, 'Hardware Team', 'Laptops, desktops, monitors, printers and peripherals', 1, SEED_DATE),
    (3, 'Application Support Team', 'Business applications, logins, installs and crashes', 1, SEED_DATE),
    (4, 'Service Desk', 'Manual triage queue for unclassified incidents', 1, SEED_DATE),
]
for team in teams:
    cur.execute("INSERT INTO `teams` (`id`, `name`, `description`, `is_active`, `created_at`) VALUES (%s, %s, %s, %s, %s)", team)

# Seed routing_rules
routing_rules = [
    (1, 1, 1, 1, SEED_DATE),
    (2, 2, 2, 1, SEED_DATE),
    (3, 3, 3, 1, SEED_DATE),
    (4, 4, 4, 1, SEED_DATE),
]
for rr in routing_rules:
    cur.execute("INSERT INTO `routing_rules` (`id`, `category_id`, `team_id`, `is_active`, `created_at`) VALUES (%s, %s, %s, %s, %s)", rr)

# Seed sla_config
sla_config = [
    (1, 'Critical', 1, 4, SEED_DATE),
    (2, 'High', 2, 8, SEED_DATE),
    (3, 'Medium', 4, 24, SEED_DATE),
    (4, 'Low', 8, 72, SEED_DATE),
]
for sc in sla_config:
    cur.execute("INSERT INTO `sla_config` (`id`, `priority`, `response_hours`, `resolution_hours`, `created_at`) VALUES (%s, %s, %s, %s, %s)", sc)

# Seed users
users = [
    (1, 'Ananya Rao', 'manager@helpdesk.local', 'scrypt:32768:8:1$UEnsOcOEthLFt3M4$eb456d15ada73710c3f06ec0405db0aa75ad464a87071a05eafe62152adb640e6116ce925ecf52a9a2db2e30612bc534a59564dd0469fdb9820c0d98323cac27', 'manager', 4, 'available', 1, SEED_DATE),
    (2, 'Rahul Verma', 'rahul@helpdesk.local', 'scrypt:32768:8:1$9UEBOX3RFyneaWdv$ca8f2b79db8faa1c89ccaa93a8b07c11d79ece47e20bcbd6c209688077f97a28dbe079c88821ae51a49fbe1fb02dda9a7a098f3fe13bfc83f4b5f4818fa29f16', 'employee', None, 'available', 1, SEED_DATE),
    (3, 'Sneha Iyer', 'sneha@helpdesk.local', 'scrypt:32768:8:1$NSPuAU920LuvF8K4$6b1c9ed7335282f26de313dbff090db055d2511fd24f742350cd0beec2072e6d8e959d13b68c6e480f26707cdbbc123d3e1f31b2436a0bfad48bc66799a53424', 'employee', None, 'available', 1, SEED_DATE),
    (4, 'Arjun Mehta', 'arjun@helpdesk.local', 'scrypt:32768:8:1$m4XyCq3LLEaNJuFb$29d7faf5e4cdc4361a937e410e7413f49f4a8a3567b35b5c1bc0defd5c0b8e6daf28ed33bd5ea051c7b4129d4df8b291e44667c6927f756eed354dcf4fe67732', 'employee', None, 'available', 1, SEED_DATE),
    (5, 'Karthik Nair', 'karthik@helpdesk.local', 'scrypt:32768:8:1$v0DM6ETF2UGFVtwy$5d4d27988f715a5807ef4301c9111e6ce993311afe63382cea541cb1e61f80d850f1810a666fa4c23f2da2f2cf9d51f0da7ba702f34188d85f0a960aefcdffbc', 'technician', 1, 'available', 1, SEED_DATE),
    (6, 'Divya Menon', 'divya@helpdesk.local', 'scrypt:32768:8:1$BihiQl8hASlpe0GU$0974e46f879d07ef994b44287e6c37ebe3207e6ebd8c1618136c1a6ff139607d563fe9c146a91c6820bd9eebda684776171c34acb82024b86e9b4591d9891a6d', 'technician', 1, 'unavailable', 1, SEED_DATE),
    (7, 'Sandeep Rao', 'sandeep@helpdesk.local', 'scrypt:32768:8:1$disTUzX3nBYAF9Fo$58f90c140e19821b8c7e5e8c5c5c5c5c5c5c5c5c5c5c5c5c5c5c5c5c5c5c5c5c5c5', 'technician', 1, 'available', 1, SEED_DATE),
    (8, 'Nisha Patel', 'nisha@helpdesk.local', 'scrypt:32768:8:1$NishaHash$test123', 'technician', 2, 'available', 1, SEED_DATE),
    (9, 'Vikram Sharma', 'vikram@helpdesk.local', 'scrypt:32768:8:1$VikramHash$test123', 'technician', 3, 'available', 1, SEED_DATE),
    (10, 'Pooja Singh', 'pooja@helpdesk.local', 'scrypt:32768:8:1$PoojaHash$test123', 'technician', 3, 'available', 1, SEED_DATE),
    (11, 'Amit Kumar', 'amit@helpdesk.local', 'scrypt:32768:8:1$AmitHash$test123', 'technician', 1, 'available', 1, SEED_DATE),
    (12, 'Ritu Gupta', 'ritu@helpdesk.local', 'scrypt:32768:8:1$RituHash$test123', 'technician', 4, 'available', 1, SEED_DATE),
]
for u in users:
    cur.execute("""INSERT INTO `users` (`id`, `name`, `email`, `password_hash`, `role`, `team_id`, `availability`, `is_active`, `last_assigned_at`, `created_at`) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""", u)

# Seed tickets
tickets = [
    (1, 'INC000001', 2, 'Wi-Fi keeps disconnecting on the 3rd floor', 'My laptop loses the Wi-Fi connection every few minutes on the 3rd floor. Reconnecting works briefly, then it drops again. Other colleagues nearby report the same issue.', 1, 'auto', 6, 'Matched network keywords: wi-fi, connection', '2026-11-24 14:05:45', 'High', 'In Progress', 1, 5, 'assigned', '2026-11-24 22:05:45', '2026-11-24 14:35:45', None, None, None, '2026-11-24 14:05:45', '2026-11-24 20:05:46'),
    (2, 'INC000002', 3, 'VPN gateway unreachable for remote staff', 'Remote team members cannot connect to the VPN since this morning. The client reports a gateway timeout and internal systems are unreachable.', 1, 'auto', 7, 'Matched network keywords: vpn, gateway, timeout', '2026-11-24 18:05:45', 'Critical', 'Assigned', 1, 6, 'assigned', '2026-11-24 22:05:45', None, None, None, None, '2026-11-24 18:05:45', '2026-11-24 20:05:46'),
    (3, 'INC000003', 4, 'DNS lookup failing for internal sites', 'Internal sites are not resolving by name, but pinging the server IP works. This started after the network maintenance window.', 1, 'auto', 5, 'Matched network keywords: dns, ip', '2026-11-22 20:05:45', 'Medium', 'Resolved', 1, 5, 'assigned', '2026-11-23 20:05:45', '2026-11-22 21:05:45', '2026-11-24 02:05:45', None, '2026-11-23 20:10:45', '2026-11-22 20:05:45', '2026-11-24 20:05:46'),
    (4, 'INC000004', 2, 'Intermittent packet loss in meeting room', 'Video calls drop in the small meeting room. A ping test shows occasional packet loss.', 1, 'auto', 4, 'Matched network keywords: packet loss, connection', '2026-11-19 20:05:45', 'Low', 'Closed', 1, 6, 'assigned', '2026-11-22 20:05:45', None, None, '2026-11-21 20:05:45', None, None, '2026-11-19 20:05:45', '2026-11-22 20:05:45'),
    (5, 'INC000005', 1, 'Laptop screen flickering', 'Laptop screen is flickering intermittently and making work impossible.', 2, 'auto', 3, 'Matched hardware keywords: screen, flickering', '2026-11-24 16:05:45', 'High', 'Assigned', 2, 7, 'assigned', '2026-11-24 22:05:45', '2026-11-24 16:10:45', None, None, None, '2026-11-24 16:05:45', '2026-11-24 20:05:46'),
]
for t in tickets:
    cur.execute("""INSERT INTO `tickets` (`id`, `ticket_number`, `requester_id`, `short_description`, `detailed_description`, `category_id`, `category_source`, `classification_score`, `classification_reason`, `classified_at`, `priority`, `status`, `team_id`, `assigned_technician_id`, `assignment_state`, `sla_deadline`, `first_response_at`, `resolved_at`, `closed_at`, `sla_breach_notified_at`, `created_at`, `updated_at`) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""", t)

conn.commit()
conn.close()
print('Database seeded successfully')