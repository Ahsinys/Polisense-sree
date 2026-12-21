"""Blueprint package. New API areas each get their own module here."""

from app.routes.admin import admin_bp
from app.routes.analyses import analyses_bp
from app.routes.analysis import analysis_bp
from app.routes.auth import auth_bp
from app.routes.expenses import expenses_bp
from app.routes.headline import headline_bp
from app.routes.health import health_bp
from app.routes.petrol import petrol_bp
from app.routes.policies import policies_bp
from app.routes.retrain import retrain_bp
from app.routes.similar import similar_bp
from app.routes.trends import trends_bp


def register_blueprints(app):
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(expenses_bp)
    app.register_blueprint(headline_bp)
    app.register_blueprint(petrol_bp)
    app.register_blueprint(analysis_bp)
    app.register_blueprint(similar_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(retrain_bp)
    app.register_blueprint(policies_bp)
    app.register_blueprint(trends_bp)
    app.register_blueprint(analyses_bp)
