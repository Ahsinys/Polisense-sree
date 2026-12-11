"""Blueprint package. New API areas each get their own module here."""

from app.routes.analysis import analysis_bp
from app.routes.auth import auth_bp
from app.routes.expenses import expenses_bp
from app.routes.health import health_bp
from app.routes.petrol import petrol_bp


def register_blueprints(app):
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(expenses_bp)
    app.register_blueprint(petrol_bp)
    app.register_blueprint(analysis_bp)
