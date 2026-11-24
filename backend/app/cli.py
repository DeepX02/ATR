"""Custom Flask CLI commands used during setup and demonstrations."""

import click
from flask import Flask
from flask.cli import with_appcontext
from sqlalchemy import inspect, text

from .extensions import db


def register_cli(app: Flask) -> None:
    app.cli.add_command(db_check)
    app.cli.add_command(seed_demo_command)


@click.command("db-check")
@with_appcontext
def db_check() -> None:
    """Verify the MySQL connection and list table row counts."""
    version, database = db.session.execute(
        text("SELECT VERSION(), DATABASE()")
    ).one()
    click.echo(f"MySQL version : {version}")
    click.echo(f"Database      : {database}")

    tables = inspect(db.engine).get_table_names()
    if not tables:
        click.echo("Tables        : none (run `flask --app run.py db upgrade`)")
        return

    click.echo(f"Tables        : {len(tables)}")
    for table in sorted(tables):
        count = db.session.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
        click.echo(f"  {table:<24} {count:>5} rows")


@click.command("seed-demo")
@with_appcontext
def seed_demo_command() -> None:
    """Load the demonstration dataset (idempotent, never overwrites data)."""
    from .seed import demo_account_list, seed_demo_data

    try:
        created = seed_demo_data()
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc

    if not created:
        click.echo("Demo data already present; nothing to do.")
        return

    click.echo("Demo data seeded successfully.")
    click.echo("Development-only accounts:")
    for email, password, role in demo_account_list():
        click.echo(f"  {role:<11} {email:<28} {password}")
