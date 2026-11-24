"""Shared pytest fixtures.

Tests run against the separate MySQL database named by TEST_DB_NAME
(`ticket_routing_test` by default) and never touch the demo database.
"""

import pytest

from backend.app import create_app
from backend.app.config import TestingConfig
from backend.app.extensions import db as _db


@pytest.fixture()
def app():
    app = create_app(TestingConfig)
    with app.app_context():
        _db.drop_all()
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
