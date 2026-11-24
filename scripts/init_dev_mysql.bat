@echo off
REM Initialise the project-local MySQL 8 data directory (run once).
setlocal
set ROOT=%~dp0..
set MYSQL_HOME=C:\Program Files\MySQL\MySQL Server 8.0
set MYSQL_BIN=%MYSQL_HOME%\bin

if exist "%ROOT%\.devmysql\data\mysql" (
    echo Dev MySQL data directory already initialised.
    exit /b 0
)

if not exist "%ROOT%\.devmysql\data" mkdir "%ROOT%\.devmysql\data"

"%MYSQL_BIN%\mysqld.exe" --initialize-insecure --basedir="%MYSQL_HOME%" --datadir="%ROOT%\.devmysql\data"
if errorlevel 1 (
    echo Failed to initialise the dev MySQL data directory.
    exit /b 1
)

echo Dev MySQL initialised at %ROOT%\.devmysql\data
echo Next: scripts\start_dev_mysql.bat
