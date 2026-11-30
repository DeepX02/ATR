@echo off
REM Prepare the project-local MySQL 8 instance:
REM   - initialise .devmysql\data (once)
REM   - create ticket_routing / ticket_routing_test databases
REM   - create the ticket_app user used by .env.example
REM Safe to run again. Requires MySQL Server 8.x installed locally.
setlocal
set "ROOT=%~dp0.."
set "PYTHON=%ROOT%\.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"
"%PYTHON%" "%ROOT%\scripts\setup_dev_mysql.py" %*
exit /b %errorlevel%
