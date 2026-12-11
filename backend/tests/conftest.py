"""Shared pytest fixtures.

The app fixture builds the Flask app with TestingConfig, creates the
tables, and drops them when the test finishes. The client fixture calls
routes in-process, so pytest does not need a running server.
"""

import pytest

from app import create_app, db


@pytest.fixture
def app():
    flask_app = create_app("testing")
    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()
