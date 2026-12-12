"""PoliSense application factory."""

import os

from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

load_dotenv()

db = SQLAlchemy()


def create_app(config_name=None):
    """Create the Flask app for one configuration.

    Pass "development", "production", or "testing". When config_name is
    omitted, APP_ENV is used. APP_ENV defaults to development.
    """
    from app.config import CONFIG_BY_NAME

    if config_name is None:
        config_name = os.environ.get("APP_ENV", "development")
    config_name = config_name.strip().lower()

    try:
        selected = CONFIG_BY_NAME[config_name]
    except KeyError as error:
        allowed = ", ".join(sorted(CONFIG_BY_NAME))
        raise ValueError(
            f"Unknown config '{config_name}'. Choose one of: {allowed}."
        ) from error

    app = Flask(__name__)
    app.config.from_object(selected)

    if config_name == "production" and not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError("DATABASE_URL must be set when APP_ENV is production.")

    db.init_app(app)

    # Importing models registers the tables on db.
    from app import models  # noqa: F401
    from app.routes import register_blueprints
    from app.sessions import ServerSideSessionInterface

    app.session_interface = ServerSideSessionInterface()
    register_blueprints(app)

    # One spaCy load for the process. A missing model does not stop startup.
    from app.nlp.extractor import load_model

    load_model()

    # Create tables so registration can store a user on a new database.
    with app.app_context():
        db.create_all()

    return app
