"""Dashboard routes and real-time JSON metrics API."""

from flask import Blueprint, jsonify, redirect, render_template, url_for
from flask_login import current_user, login_required
from models.parking_alert import ParkingAlert
from models.parking_record import ParkingRecord
from models.payment import Payment
from models.reservation import Reservation
from services.parking_analytics import ParkingAnalyticsEngine
from utils.decorators import api_exception_handler

dashboard_bp = Blueprint("dashboard", __name__)
_analytics_engine = ParkingAnalyticsEngine()


@dashboard_bp.route("/")
def index():
    """Root entrypoint redirecting authenticated users to dashboard or guests to login."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.dashboard"))
    return redirect(url_for("auth.login"))


@dashboard_bp.route("/dashboard")
@login_required
def dashboard():
    """Render main smart parking overview dashboard backed by live DB metrics."""
    metrics = _analytics_engine.get_dashboard_metrics()
    recent_entries = (
        ParkingRecord.query.order_by(ParkingRecord.entry_time.desc()).limit(6).all()
    )
    recent_exits = (
        ParkingRecord.query.filter(ParkingRecord.exit_time.isnot(None))
        .order_by(ParkingRecord.exit_time.desc())
        .limit(6)
        .all()
    )
    latest_reservations = (
        Reservation.query.order_by(Reservation.created_at.desc()).limit(6).all()
    )
    recent_payments = (
        Payment.query.order_by(Payment.payment_date.desc()).limit(6).all()
    )
    open_alerts = (
        ParkingAlert.query.filter_by(alert_status="OPEN")
        .order_by(ParkingAlert.alert_timestamp.desc())
        .limit(6)
        .all()
    )
    return render_template(
        "dashboard.html",
        metrics=metrics,
        recent_entries=recent_entries,
        recent_exits=recent_exits,
        latest_reservations=latest_reservations,
        recent_payments=recent_payments,
        open_alerts=open_alerts,
    )


@dashboard_bp.route("/api/dashboard/metrics")
@login_required
@api_exception_handler
def api_dashboard_metrics():
    """Return live dashboard KPIs, charts, and activity feeds for auto-refresh."""
    metrics = _analytics_engine.get_dashboard_metrics()
    recent_entries = [
        r.to_dict()
        for r in ParkingRecord.query.order_by(ParkingRecord.entry_time.desc()).limit(6).all()
    ]
    recent_exits = [
        r.to_dict()
        for r in ParkingRecord.query.filter(ParkingRecord.exit_time.isnot(None))
        .order_by(ParkingRecord.exit_time.desc())
        .limit(6)
        .all()
    ]
    open_alerts = [
        a.to_dict()
        for a in ParkingAlert.query.filter_by(alert_status="OPEN")
        .order_by(ParkingAlert.alert_timestamp.desc())
        .limit(6)
        .all()
    ]
    return jsonify(
        {
            "success": True,
            "kpis": metrics["kpis"],
            "charts": metrics["charts"],
            "recent_entries": recent_entries,
            "recent_exits": recent_exits,
            "open_alerts": open_alerts,
        }
    )
