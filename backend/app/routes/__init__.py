"""Blueprint package. New API areas each get their own module here."""

from app.routes.health import health_bp


def register_blueprints(app):
    app.register_blueprint(health_bp)
