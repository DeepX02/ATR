@echo off
REM Start the project-local MySQL 8 instance on 127.0.0.1:3307.
REM The machine's main MySQL80 service on port 3306 is left untouched.
setlocal
set ROOT=%~dp0..
set MYSQL_HOME=C:\Program Files\MySQL\MySQL Server 8.0

if not exist "%ROOT%\.devmysql\data\mysql" (
    echo Dev MySQL is not initialised. Run scripts\init_dev_mysql.bat first.
    exit /b 1
)

start "TicketRouting MySQL 3307" /min "%MYSQL_HOME%\bin\mysqld.exe" ^
  --basedir="%MYSQL_HOME%" ^
  --datadir="%ROOT%\.devmysql\data" ^
  --port=3307 ^
  --bind-address=127.0.0.1 ^
  --mysqlx=OFF ^
  --log-error="%ROOT%\.devmysql\mysqld.err"

echo Dev MySQL starting on 127.0.0.1:3307
echo Log: %ROOT%\.devmysql\mysqld.err
