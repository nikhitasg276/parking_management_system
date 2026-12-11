"""Flask Blueprint registration."""

from routes.admin_routes import admin_bp
from routes.analytics_routes import analytics_bp
from routes.auth_routes import auth_bp
from routes.dashboard_routes import dashboard_bp
from routes.parking_routes import parking_bp
from routes.payment_routes import payment_bp
from routes.report_routes import report_bp
from routes.reservation_routes import reservation_bp
from routes.vehicle_routes import vehicle_bp


def register_blueprints(app) -> None:
    """Attach all modular blueprints to the Flask application."""
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(parking_bp)
    app.register_blueprint(vehicle_bp)
    app.register_blueprint(reservation_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(admin_bp)
