"""Parking analytics routes powered by Pandas and NumPy."""

from flask import Blueprint, jsonify, render_template, request
from flask_login import login_required
from services.parking_analytics import ParkingAnalyticsEngine
from utils.decorators import admin_required, api_exception_handler

analytics_bp = Blueprint("analytics", __name__)
_analytics_engine = ParkingAnalyticsEngine()


@analytics_bp.route("/analytics")
@login_required
@admin_required
def analytics():
    """Render Pandas/NumPy statistical parking analytics dashboard."""
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    data = _analytics_engine.get_full_analytics(start_date=start_date, end_date=end_date)
    return render_template(
        "analytics.html",
        analytics=data,
        start_date=start_date,
        end_date=end_date,
    )


@analytics_bp.route("/api/analytics")
@login_required
@admin_required
@api_exception_handler
def api_analytics():
    """Return statistical analytics JSON for Chart.js."""
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    data = _analytics_engine.get_full_analytics(start_date=start_date, end_date=end_date)
    return jsonify({"success": True, **data})
