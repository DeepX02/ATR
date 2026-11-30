@echo off
REM Stop the project-local MySQL 8 instance.
setlocal
set "PORT=3307"
if not "%MYSQL_PORT%"=="" set "PORT=%MYSQL_PORT%"

set "MYSQL_BIN="
if defined MYSQL_HOME if exist "%MYSQL_HOME%\bin\mysqladmin.exe" set "MYSQL_BIN=%MYSQL_HOME%\bin"
if not defined MYSQL_BIN for %%V in (8.0 8.4 9.0 9.1) do (
  if not defined MYSQL_BIN if exist "%ProgramFiles%\MySQL\MySQL Server %%V\bin\mysqladmin.exe" set "MYSQL_BIN=%ProgramFiles%\MySQL\MySQL Server %%V\bin"
)
if not defined MYSQL_BIN for %%I in (mysqladmin.exe) do set "MYSQL_BIN=%%~dpI"
if not defined MYSQL_BIN (
  echo MySQL Server 8.x not found. Install it or set MYSQL_HOME to its folder.
  exit /b 1
)

"%MYSQL_BIN%\mysqladmin.exe" -h 127.0.0.1 -P %PORT% -u root --skip-password shutdown
