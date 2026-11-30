"""Prepare the project-local MySQL 8 instance used for local development.

This script is idempotent. It:

1. Finds a MySQL 8 installation (MYSQL_HOME, the default Program Files
   locations, or ``mysqld`` on PATH).
2. Initialises the project data directory (``.devmysql/data``) if needed.
3. Ensures the ``ticket_routing`` and ``ticket_routing_test`` databases exist.
4. Ensures the local ``ticket_app`` user exists with the development password.

It does not touch a MySQL service already installed on port 3306. When the
project instance is not running, the script starts it temporarily to apply the
bootstrap SQL and shuts it down again. Use ``scripts\\start_dev_mysql.bat`` for
normal day-to-day startup.

Usage:
    python scripts\\setup_dev_mysql.py
    python scripts\\setup_dev_mysql.py --port 3307 --datadir .devmysql\\data
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PORT = 3307
APP_DB = "ticket_routing"
TEST_DB = "ticket_routing_test"
APP_USER = "ticket_app"
APP_PASSWORD = "TicketAppDev#2026"

MYSQL_VERSIONS = ("8.0", "8.4", "9.0", "9.1")


def fail(message: str, code: int = 1) -> NoReturn:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(code)


def find_mysql_home(explicit: str | None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    if os.environ.get("MYSQL_HOME"):
        candidates.append(Path(os.environ["MYSQL_HOME"]))

    program_dirs = [
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        r"C:\Program Files",
        r"C:\Program Files (x86)",
    ]
    for base in program_dirs:
        if not base:
            continue
        for version in MYSQL_VERSIONS:
            candidates.append(Path(base) / "MySQL" / f"MySQL Server {version}")

    on_path = shutil.which("mysqld")
    if on_path:
        candidates.append(Path(on_path).resolve().parent.parent)

    for candidate in candidates:
        if (candidate / "bin" / "mysqld.exe").exists():
            return candidate
    return None


def port_is_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def wait_for_port(port: int, timeout: float = 90.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if port_is_open(port):
            return True
        time.sleep(0.5)
    return False


def bootstrap_sql() -> str:
    statements = [
        f"CREATE DATABASE IF NOT EXISTS `{APP_DB}` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;",
        f"CREATE DATABASE IF NOT EXISTS `{TEST_DB}` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;",
    ]
    for host in ("127.0.0.1", "localhost"):
        statements.extend(
            [
                f"CREATE USER IF NOT EXISTS '{APP_USER}'@'{host}' "
                f"IDENTIFIED BY '{APP_PASSWORD}';",
                f"ALTER USER '{APP_USER}'@'{host}' "
                f"IDENTIFIED BY '{APP_PASSWORD}';",
                f"GRANT ALL PRIVILEGES ON `{APP_DB}`.* TO '{APP_USER}'@'{host}';",
                f"GRANT ALL PRIVILEGES ON `{TEST_DB}`.* TO '{APP_USER}'@'{host}';",
            ]
        )
    statements.append("FLUSH PRIVILEGES;")
    return "\n".join(statements)


def run_checked(command: list[str], description: str) -> None:
    result = subprocess.run(
        command,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if result.returncode != 0:
        output = (result.stdout or "").strip()
        fail(f"{description} failed (exit {result.returncode}).\n{output}")


def apply_bootstrap(mysql: Path, port: int) -> None:
    run_checked(
        [
            str(mysql),
            "--protocol=TCP",
            "-h",
            "127.0.0.1",
            "-P",
            str(port),
            "-u",
            "root",
            "--skip-password",
            "--default-character-set=utf8mb4",
            "-e",
            bootstrap_sql(),
        ],
        "Creating databases and the ticket_app user",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mysql-home", help="MySQL Server installation directory")
    parser.add_argument(
        "--datadir",
        type=Path,
        default=ROOT / ".devmysql" / "data",
        help="MySQL data directory (default: .devmysql/data)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"local MySQL port (default: {DEFAULT_PORT})",
    )
    args = parser.parse_args()

    home = find_mysql_home(args.mysql_home)
    if home is None:
        fail(
            "MySQL Server 8.x was not found.\n"
            "Install MySQL Server 8.x, or set MYSQL_HOME to its install folder, e.g.\n"
            '  set MYSQL_HOME=C:\\Program Files\\MySQL\\MySQL Server 8.0'
        )

    mysqld = home / "bin" / "mysqld.exe"
    mysql = home / "bin" / "mysql.exe"
    mysqladmin = home / "bin" / "mysqladmin.exe"
    for binary in (mysqld, mysql, mysqladmin):
        if not binary.exists():
            fail(f"Required MySQL binary not found: {binary}")

    datadir = args.datadir.resolve()
    already_initialised = (datadir / "mysql").exists()
    print(f"MySQL install : {home}")
    print(f"Data directory: {datadir}")
    print(f"Port          : {args.port}")

    if not already_initialised:
        datadir.mkdir(parents=True, exist_ok=True)
        print("Initialising a fresh MySQL data directory (one-time step)...")
        run_checked(
            [
                str(mysqld),
                "--no-defaults",
                "--initialize-insecure",
                f"--basedir={home}",
                f"--datadir={datadir}",
            ],
            "Initialising the MySQL data directory",
        )
    else:
        print("Data directory already initialised.")

    if port_is_open(args.port):
        print(f"Using the MySQL instance already running on port {args.port}.")
        apply_bootstrap(mysql, args.port)
        print("Databases and ticket_app user are ready.")
        return

    log_file = datadir.parent / "mysqld-setup.err"
    print("Starting a temporary MySQL instance to apply the bootstrap SQL...")
    proc = subprocess.Popen(
        [
            str(mysqld),
            "--no-defaults",
            f"--basedir={home}",
            f"--datadir={datadir}",
            f"--port={args.port}",
            "--bind-address=127.0.0.1",
            "--mysqlx=OFF",
            f"--log-error={log_file}",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    try:
        if not wait_for_port(args.port):
            fail(
                "The temporary MySQL instance did not start.\n"
                f"Check the log: {log_file}"
            )
        apply_bootstrap(mysql, args.port)
    finally:
        if proc.poll() is None:
            subprocess.run(
                [
                    str(mysqladmin),
                    "--protocol=TCP",
                    "-h",
                    "127.0.0.1",
                    "-P",
                    str(args.port),
                    "-u",
                    "root",
                    "--skip-password",
                    "shutdown",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.terminate()

    print("")
    print("MySQL is ready.")
    print("Next steps:")
    print(r"  scripts\start_dev_mysql.bat")
    print(r"  .venv\Scripts\activate")
    print(r"  flask --app run.py db upgrade")
    print(r"  flask --app run.py seed-demo")
    print(r"  flask --app run.py")


if __name__ == "__main__":
    main()
