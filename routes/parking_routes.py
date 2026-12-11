"""Parking slots, live monitor, and vehicle entry/exit routes."""

from datetime import datetime
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from config import Config
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.vehicle import Vehicle
from services.parking_slot_manager import ParkingSlotManager
from services.transaction_processor import TransactionProcessor
from utils.decorators import admin_required, api_exception_handler
from utils.validators import DomainRuleError, ValidationError

parking_bp = Blueprint("parking", __name__)
_slot_manager = ParkingSlotManager()
_tx_processor = TransactionProcessor()


@parking_bp.route("/parking-slots", methods=["GET", "POST"])
@login_required
def parking_slots():
    """View and manage parking slots (CRUD restricted to admins)."""
    if request.method == "POST":
        if not current_user.is_admin:
            flash("Administrator privileges required to modify parking slots.", "danger")
            return redirect(url_for("parking.parking_slots"))

        action = request.form.get("action", "create")
        try:
            if action == "create":
                _slot_manager.create_slot(
                    slot_number=request.form.get("slot_number", ""),
                    parking_floor=request.form.get("parking_floor", "F1"),
                    parking_zone=request.form.get("parking_zone", "Zone A"),
                    vehicle_category=request.form.get("vehicle_category", "FOUR_WHEELER"),
                    hourly_rate=request.form.get("hourly_rate"),
                    notes=request.form.get("notes", ""),
                    actor=current_user.username,
                )
                flash("Parking slot created successfully.", "success")
            elif action == "update":
                _slot_manager.update_slot(
                    slot_id=int(request.form.get("slot_id")),
                    parking_floor=request.form.get("parking_floor"),
                    parking_zone=request.form.get("parking_zone"),
                    vehicle_category=request.form.get("vehicle_category"),
                    hourly_rate=request.form.get("hourly_rate"),
                    slot_status=request.form.get("slot_status"),
                    notes=request.form.get("notes"),
                    actor=current_user.username,
                )
                flash("Parking slot updated.", "success")
            elif action == "maintenance":
                enable = request.form.get("enable") == "true"
                _slot_manager.set_maintenance(
                    slot_id=int(request.form.get("slot_id")),
                    enable=enable,
                    notes=request.form.get("notes", "Scheduled maintenance"),
                    actor=current_user.username,
                )
                flash("Slot maintenance status updated.", "info")
            elif action == "delete":
                _slot_manager.delete_slot(
                    slot_id=int(request.form.get("slot_id")),
                    actor=current_user.username,
                )
                flash("Parking slot deleted.", "success")
        except (ValidationError, DomainRuleError, ValueError) as exc:
            flash(str(exc), "danger")
        return redirect(url_for("parking.parking_slots"))

    floor = request.args.get("floor", "")
    zone = request.args.get("zone", "")
    category = request.args.get("category", "")
    status = request.args.get("status", "")
    search = request.args.get("search", "")

    slots = _slot_manager.list_slots(
        floor=floor, zone=zone, category=category, status=status, search=search
    )
    summary = _slot_manager.get_availability_summary()
    all_slots = ParkingSlot.query.all()
    floors = sorted({s.parking_floor for s in all_slots})
    zones = sorted({s.parking_zone for s in all_slots})

    return render_template(
        "parking_slots.html",
        slots=slots,
        summary=summary,
        floors=floors,
        zones=zones,
        categories=Config.VEHICLE_CATEGORIES,
        statuses=Config.SLOT_STATUSES,
        filters={
            "floor": floor,
            "zone": zone,
            "category": category,
            "status": status,
            "search": search,
        },
    )


@parking_bp.route("/live-monitor")
@login_required
def live_monitor():
    """Interactive visual grid live parking monitor."""
    slots = _slot_manager.list_slots()
    summary = _slot_manager.get_availability_summary()
    floors = sorted({s.parking_floor for s in slots})
    zones = sorted({s.parking_zone for s in slots})
    return render_template(
        "live_monitor.html",
        slots=[s.to_dict() for s in slots],
        summary=summary,
        floors=floors,
        zones=zones,
        categories=Config.VEHICLE_CATEGORIES,
        statuses=Config.SLOT_STATUSES,
    )


@parking_bp.route("/api/live-monitor")
@login_required
@api_exception_handler
def api_live_monitor():
    """Database-driven JSON endpoint for live monitor polling."""
    floor = request.args.get("floor", "")
    zone = request.args.get("zone", "")
    category = request.args.get("category", "")
    status = request.args.get("status", "")
    search = request.args.get("search", "")
    slots = _slot_manager.list_slots(
        floor=floor, zone=zone, category=category, status=status, search=search
    )
    summary = _slot_manager.get_availability_summary()
    return jsonify(
        {
            "success": True,
            "slots": [s.to_dict() for s in slots],
            "summary": summary,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
        }
    )


@parking_bp.route("/api/live-monitor/status", methods=["POST"])
@login_required
@admin_required
@api_exception_handler
def api_update_slot_status():
    """Allow admin to toggle slot status (AVAILABLE / MAINTENANCE) directly from live monitor."""
    data = request.get_json(silent=True) or request.form
    slot_id = int(data.get("slot_id"))
    new_status = (data.get("status") or "").upper()
    slot = _slot_manager.update_slot(
        slot_id=slot_id,
        slot_status=new_status,
        notes=data.get("notes", ""),
        actor=current_user.username,
    )
    return jsonify({"success": True, "slot": slot.to_dict()})


@parking_bp.route("/vehicle-entry", methods=["GET", "POST"])
@login_required
@admin_required
def vehicle_entry():
    """Vehicle entry gate console with automatic rule-based slot allocation."""
    created_record = None
    if request.method == "POST":
        try:
            entry_dt = None
            raw_dt = (request.form.get("entry_time") or "").strip()
            if raw_dt:
                entry_dt = datetime.strptime(raw_dt, "%Y-%m-%dT%H:%M")

            created_record = _tx_processor.process_vehicle_entry(
                registration_number=request.form.get("registration_number", ""),
                owner_name=request.form.get("owner_name", ""),
                owner_contact=request.form.get("owner_contact", ""),
                vehicle_category=request.form.get("vehicle_category", "FOUR_WHEELER"),
                preferred_zone=request.form.get("preferred_zone", ""),
                entry_time=entry_dt,
                actor=current_user.username,
            )
            flash(
                f"Vehicle {created_record.vehicle.registration_number} assigned to Slot "
                f"{created_record.slot.slot_number} (Ticket: {created_record.ticket_id}).",
                "success",
            )
        except (ValidationError, DomainRuleError, ValueError) as exc:
            flash(str(exc), "danger")

    zones = sorted({s.parking_zone for s in ParkingSlot.query.all()})
    active_records = (
        ParkingRecord.query.filter_by(record_status="ACTIVE")
        .order_by(ParkingRecord.entry_time.desc())
        .all()
    )
    registered_vehicles = Vehicle.query.order_by(Vehicle.registration_number).all()
    summary = _slot_manager.get_availability_summary()
    return render_template(
        "vehicle_entry.html",
        categories=Config.VEHICLE_CATEGORIES,
        zones=zones,
        active_records=active_records,
        registered_vehicles=registered_vehicles,
        summary=summary,
        created_record=created_record,
        now_iso=datetime.now().strftime("%Y-%m-%dT%H:%M"),
    )


@parking_bp.route("/vehicle-exit", methods=["GET", "POST"])
@login_required
@admin_required
def vehicle_exit():
    """Vehicle exit gate console with Python fee engine & payment checkout."""
    exit_result = None
    preview_data = None
    identifier = (request.args.get("identifier") or request.form.get("identifier") or "").strip()

    if request.method == "POST":
        action = request.form.get("action", "checkout")
        discount_code = request.form.get("discount_code", "NONE")
        if action == "preview":
            try:
                preview_data = _tx_processor.preview_exit_billing(
                    identifier=identifier,
                    discount_code=discount_code,
                )
            except (ValidationError, DomainRuleError) as exc:
                flash(str(exc), "danger")
        else:
            try:
                pay_now = request.form.get("pay_now", "yes") == "yes"
                exit_result = _tx_processor.process_vehicle_exit(
                    identifier=identifier,
                    discount_code=discount_code,
                    payment_method=request.form.get("payment_method", "UPI"),
                    pay_now=pay_now,
                    actor=current_user.username,
                )
                flash(
                    f"Exit completed for {exit_result['record']['registration_number']}. "
                    f"Final Fee: ₹{exit_result['breakdown']['final_amount']:.2f} "
                    f"({exit_result['payment']['payment_status']}).",
                    "success",
                )
            except (ValidationError, DomainRuleError) as exc:
                flash(str(exc), "danger")

    active_records = (
        ParkingRecord.query.filter_by(record_status="ACTIVE")
        .order_by(ParkingRecord.entry_time.desc())
        .all()
    )
    completed_history = (
        ParkingRecord.query.filter_by(record_status="COMPLETED")
        .order_by(ParkingRecord.exit_time.desc())
        .limit(20)
        .all()
    )
    return render_template(
        "vehicle_exit.html",
        active_records=active_records,
        completed_history=completed_history,
        discounts=Config.DEFAULT_DISCOUNT_RULES,
        payment_methods=Config.PAYMENT_METHODS,
        identifier=identifier,
        preview_data=preview_data,
        exit_result=exit_result,
    )


@parking_bp.route("/api/exit-preview")
@login_required
@admin_required
@api_exception_handler
def api_exit_preview():
    """Live Python-computed fee preview API for vehicle exit form."""
    identifier = request.args.get("identifier", "")
    discount_code = request.args.get("discount_code", "NONE")
    data = _tx_processor.preview_exit_billing(identifier=identifier, discount_code=discount_code)
    return jsonify({"success": True, **data})
