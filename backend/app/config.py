"""Configuration selected by the APP_ENV environment variable.

development uses a SQLite file in the backend folder.
production reads a PostgreSQL URL from DATABASE_URL.
testing uses an in-memory SQLite database for pytest.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.pool import StaticPool

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _sqlite_file_uri(path: Path) -> str:
    """Build a Windows-safe SQLite URI from an absolute path."""
    return "sqlite:///" + path.resolve().as_posix()


def _postgres_database_url():
    """Read DATABASE_URL and attach the psycopg2 driver name.

    Some hosts provide postgres://. SQLAlchemy uses postgresql+psycopg2://
    with the psycopg2-binary package installed by this project.
    """
    url = os.environ.get("DATABASE_URL") or None
    if not url:
        return None
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # The session cookie carries only a random id. SameSite and HttpOnly
    # keep that id off other sites and off page scripts.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = _sqlite_file_uri(BACKEND_DIR / "polisense_dev.db")
    USE_LEARNED_WEIGHTS = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SQLALCHEMY_DATABASE_URI = _postgres_database_url()
    USE_LEARNED_WEIGHTS = True


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    USE_LEARNED_WEIGHTS = False
    # One shared connection, so tables created in a test are visible
    # to the requests that test makes.
    SQLALCHEMY_ENGINE_OPTIONS = {
        "poolclass": StaticPool,
        "connect_args": {"check_same_thread": False},
    }


CONFIG_BY_NAME = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
