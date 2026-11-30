@echo off
REM Start the project-local MySQL 8 instance on 127.0.0.1:3307.
REM The machine's main MySQL80 service on port 3306 is left untouched.
setlocal
set "ROOT=%~dp0.."
set "PORT=3307"
if not "%MYSQL_PORT%"=="" set "PORT=%MYSQL_PORT%"

set "MYSQL_BIN="
if defined MYSQL_HOME if exist "%MYSQL_HOME%\bin\mysqld.exe" set "MYSQL_BIN=%MYSQL_HOME%\bin"
if not defined MYSQL_BIN for %%V in (8.0 8.4 9.0 9.1) do (
  if not defined MYSQL_BIN if exist "%ProgramFiles%\MySQL\MySQL Server %%V\bin\mysqld.exe" set "MYSQL_BIN=%ProgramFiles%\MySQL\MySQL Server %%V\bin"
)
if not defined MYSQL_BIN for %%I in (mysqld.exe) do set "MYSQL_BIN=%%~dpI"
if not defined MYSQL_BIN (
  echo MySQL Server 8.x not found. Install it or set MYSQL_HOME to its folder.
  exit /b 1
)

if not exist "%ROOT%\.devmysql\data\mysql" (
  echo Dev MySQL is not initialised. Run scripts\init_dev_mysql.bat first.
  exit /b 1
)

for %%B in ("%MYSQL_BIN%") do set "MYSQL_BASEDIR=%%~dpB"

start "TicketRouting MySQL %PORT%" /min "%MYSQL_BIN%\mysqld.exe" ^
  --basedir="%MYSQL_BASEDIR%" ^
  --datadir="%ROOT%\.devmysql\data" ^
  --port=%PORT% ^
  --bind-address=127.0.0.1 ^
  --mysqlx=OFF ^
  --log-error="%ROOT%\.devmysql\mysqld.err"

echo Dev MySQL starting on 127.0.0.1:%PORT%
echo Log: %ROOT%\.devmysql\mysqld.err
