"""Application configuration loaded from environment variables."""

import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


def _database_uri(name_env: str = "DB_NAME", default_name: str = "ticket_routing") -> str:
    """Build a MySQL URI from DB_* variables, unless DATABASE_URL is set."""
    explicit = os.getenv("DATABASE_URL")
    if explicit:
        return explicit

    user = quote_plus(os.getenv("DB_USER", "ticket_app"))
    password = quote_plus(os.getenv("DB_PASSWORD", ""))
    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "3306")
    name = os.getenv(name_env, default_name)
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4"


class Config:
    """Base configuration shared by development and production runs."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    # Session hardening
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=int(os.getenv("SESSION_HOURS", "8")))

    # CSRF (Flask-WTF). Tokens are sent by the frontend in X-CSRFToken.
    WTF_CSRF_TIME_LIMIT = None

    # Application constants
    TICKETS_PER_PAGE = 20
    MAX_PAGE_SIZE = 100
    SLA_AT_RISK_FRACTION = 0.25


class TestingConfig(Config):
    """Configuration used by pytest; uses a separate database and no CSRF."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "TEST_DATABASE_URL",
        _database_uri("TEST_DB_NAME", "ticket_routing_test"),
    )
