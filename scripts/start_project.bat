@echo off
====================================================================
 Automated Ticket Assignment and Routing System — On‑Demand Start
====================================================================

This script assumes you have already cloned the repository and have
administrative rights to start MySQL on this machine.

It performs the following:
 1. Creates a Python virtual‑env (if missing) and installs dependencies.
 2. Initialises the project‑local MySQL 8 instance on 127.0.0.1:3307
    (first‑time only – creates .devmysql\data, databases and the
    ticket_app user).
 3. Starts MySQL on port 3307.
 4. Runs Alembic migration + seed data.
 5. Launches the Flask development server at http://127.0.0.1:5000.

Once the Flask server is running, the script prints a ready message and
a list of the demo accounts you can log in with.

--- 

:: ----- Step 0 — virtual environment -----
if not exist .venv (
    echo Creating virtual environment ...
    python -m venv .venv
)
call .venv\Scripts\activate
echo Installing/updating dependencies ...
pip install -r requirements.txt --upgrade --quiet

:: ----- Step 1 — MySQL data directory (first time only) -----
if not exist .\devmysql\data\mysql (
    echo Initialising MySQL data directory (one‑time step) ...
    call scripts\init_dev_mysql.bat
) else (
    echo MySQL data directory already initialised.
)

:: ----- Step 2 — Start MySQL on 3307 -----
echo Starting MySQL on 127.0.0.1:3307 ...
call scripts\start_dev_mysql.bat
timeout /t 3 /nobreak >nul

:: ----- Step 3 — Database migration + seed -----
echo Running database migration ...
flask --app run.py db upgrade
echo Seeding demo data ...
flask --app run.py seed-demo

:: ----- Step 4 — Launch Flask -----
echo.
echo Launching Flask server at http://127.0.0.1:5000 ...
flask --app run.py
:: The line above blocks; when the server is stopped the rest runs.

:: ----- OPTIONAL: Print demo account list after server exits -----
echo.
echo ================================================================
 echo Demo accounts (username / password):
 echo ----------------------------------------
 echo Manager     : manager@helpdesk.local / Manager@123
 echo Employee    : rahul@helpdesk.local     / Employee@123
 echo Employee    : sneha@helpdesk.local     / Employee@123
 echo Employee    : arjun@helpdesk.local     / Employee@123
 echo Technician  : karthik@helpdesk.local   / Technician@123
 echo Technician  : divya@helpdesk.local     / Technician@123 (unavailable)
 echo Technician  : sandeep@helpdesk.local   / Technician@123
 echo Technician  : vikram@helpdesk.local    / Technician@123
 echo Technician  : pooja@helpdesk.local     / Technician@123
 echo Technician  : amit@helpdesk.local      / Technician@123 (Service Desk)
 echo Technician  : ritu@helpdesk.local      / Technician@123 (Service Desk)
 echo ================================================================
echo.
echo Server stopped. To restart later run: scripts\start_dev_mysql.bat & flask --app run.py
echo.
