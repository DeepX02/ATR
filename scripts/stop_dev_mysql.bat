@echo off
REM Stop the project-local MySQL 8 instance.
setlocal
"%ProgramFiles%\MySQL\MySQL Server 8.0\bin\mysqladmin.exe" -h 127.0.0.1 -P 3307 -u root --skip-password shutdown
