"""Parking reservation routes and overlap-free slot search API."""

from datetime import datetime
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from config import Config
from models.parking_slot import ParkingSlot
from models.vehicle import Vehicle
from services.reservation_manager import ReservationManager
from utils.decorators import api_exception_handler
from utils.validators import DomainRuleError, ValidationError

reservation_bp = Blueprint("reservations", __name__)
_res_manager = ReservationManager()


@reservation_bp.route("/reservations", methods=["GET", "POST"])
@login_required
def reservations():
    """Interactive parking reservation page for users and administrators."""
    if request.method == "POST":
        action = request.form.get("action", "create")
        try:
            if action == "create":
                slot_raw = request.form.get("slot_id")
                slot_id = int(slot_raw) if slot_raw else None
                res = _res_manager.create_reservation(
                    user_id=current_user.id,
                    vehicle_id=int(request.form.get("vehicle_id")),
                    res_date_str=request.form.get("reservation_date", ""),
                    start_time_str=request.form.get("start_time", ""),
                    end_time_str=request.form.get("expected_end_time", ""),
                    vehicle_category=request.form.get("vehicle_category", ""),
                    preferred_zone=request.form.get("preferred_zone", ""),
                    slot_id=slot_id,
                    payment_method=request.form.get("payment_method", "UPI"),
                    actor=current_user.username,
                )
                flash(
                    f"Reservation {res.reservation_code} confirmed for slot {res.slot.slot_number}!",
                    "success",
                )
            elif action == "cancel":
                _res_manager.cancel_reservation(
                    reservation_id=int(request.form.get("reservation_id")),
                    actor_user_id=current_user.id,
                    is_admin=current_user.is_admin,
                    actor=current_user.username,
                )
                flash("Reservation cancelled and eligible booking fee refunded.", "info")
        except (ValidationError, DomainRuleError, ValueError) as exc:
            flash(str(exc), "danger")
        return redirect(url_for("reservations.reservations"))

    status_filter = request.args.get("status", "")
    search = request.args.get("search", "")
    user_filter = None if current_user.is_admin else current_user.id
    res_list = _res_manager.list_reservations(
        user_id=user_filter, status=status_filter, search=search
    )

    vehicles = (
        Vehicle.query.order_by(Vehicle.registration_number).all()
        if current_user.is_admin
        else Vehicle.query.filter_by(account_id=current_user.id).all()
    )
    zones = sorted({s.parking_zone for s in ParkingSlot.query.all()})
    available_slots = ParkingSlot.query.filter(ParkingSlot.slot_status != "MAINTENANCE").order_by(
        ParkingSlot.slot_number
    ).all()

    return render_template(
        "reservations.html",
        reservations=res_list,
        vehicles=vehicles,
        zones=zones,
        available_slots=available_slots,
        categories=Config.VEHICLE_CATEGORIES,
        statuses=Config.RESERVATION_STATUSES,
        payment_methods=Config.PAYMENT_METHODS,
        today_str=datetime.now().strftime("%Y-%m-%d"),
        filters={"status": status_filter, "search": search},
    )


@reservation_bp.route("/api/reservations/available-slots")
@login_required
@api_exception_handler
def api_available_slots():
    """Return compatible, non-overlapping slots for a chosen date and time window."""
    category = request.args.get("category", "FOUR_WHEELER")
    res_date_str = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
    start_time = request.args.get("start_time", "09:00")
    end_time = request.args.get("end_time", "11:00")
    zone = request.args.get("zone", "")

    res_date = datetime.strptime(res_date_str, "%Y-%m-%d").date()
    slots = _res_manager.find_available_slots_for_window(
        vehicle_category=category,
        res_date=res_date,
        start_time_str=start_time,
        end_time_str=end_time,
        preferred_zone=zone,
    )
    return jsonify({"success": True, "slots": [s.to_dict() for s in slots]})
