"""Application factory and WSGI entrypoint for the Parking Management System."""

import os
from pathlib import Path
from flask import Flask, jsonify, render_template
from sqlalchemy.exc import IntegrityError
from werkzeug.middleware.proxy_fix import ProxyFix
from config import Config
from models import *  # noqa: F401,F403 - ensure SQLAlchemy registers all tables
from models.parking_alert import ParkingAlert
from routes import register_blueprints
from services.seed_data import seed_initial_data
from utils.database import db, login_manager
from utils.logger import setup_logger

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    # Support HTTPS reverse proxies (Render, Railway, PythonAnywhere)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    for dir_key in ("INSTANCE_DIR", "GENERATED_REPORTS_DIR", "DATASETS_DIR", "LOG_DIR"):
        path = app.config.get(dir_key)
        if path:
            Path(path).mkdir(parents=True, exist_ok=True)

    setup_logger(Path(app.config["LOG_DIR"]))

    db.init_app(app)
    login_manager.init_app(app)
    register_blueprints(app)

    @app.route("/health")
    def healthcheck():
        """Cloud platform health check endpoint."""
        return jsonify({"status": "ok", "service": "parking-management-system"}), 200

    @app.context_processor
    def inject_globals():
        try:
            open_alert_count = ParkingAlert.query.filter_by(alert_status="OPEN").count()
        except Exception:
            open_alert_count = 0
        return {
            "open_alert_count": open_alert_count,
            "currency_symbol": app.config.get("CURRENCY_SYMBOL", "₹"),
        }

    @app.errorhandler(403)
    def forbidden(_err):
        return (
            render_template(
                "error.html",
                code=403,
                message="Administrator access is required for this section.",
            ),
            403,
        )

    @app.errorhandler(404)
    def not_found(_err):
        return (
            render_template(
                "error.html", code=404, message="The requested page could not be found."
            ),
            404,
        )

    @app.errorhandler(413)
    def file_too_large(_err):
        return (
            render_template(
                "error.html",
                code=413,
                message="Uploaded file exceeds the 5 MB maximum allowed size.",
            ),
            413,
        )

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING", False):
            try:
                seed_initial_data(Path(app.config["DATASETS_DIR"]))
            except IntegrityError:
                db.session.rollback()

    return app


app = create_app()


if __name__ == "__main__":
    debug_flag = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=debug_flag, host="0.0.0.0", port=port)
