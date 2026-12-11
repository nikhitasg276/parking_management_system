"""Vehicle management routes (registration, editing, deletion, CSV import, search, history)."""

import io
import pandas as pd
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from config import Config
from models.vehicle import Vehicle
from services.vehicle_manager import VehicleManager
from utils.validators import DomainRuleError, ValidationError

vehicle_bp = Blueprint("vehicles", __name__)
_vehicle_manager = VehicleManager()


@vehicle_bp.route("/vehicles", methods=["GET", "POST"])
@login_required
def vehicles():
    """List, search, filter, sort, create, update, and delete vehicles."""
    if request.method == "POST":
        action = request.form.get("action", "create")
        try:
            if action == "create":
                _vehicle_manager.add_vehicle(
                    registration_number=request.form.get("registration_number", ""),
                    owner_name=request.form.get("owner_name", current_user.full_name),
                    owner_contact=request.form.get("owner_contact", current_user.phone),
                    vehicle_type=request.form.get("vehicle_type", "FOUR_WHEELER"),
                    vehicle_model=request.form.get("vehicle_model", "Standard"),
                    vehicle_color=request.form.get("vehicle_color", "Silver"),
                    account_id=current_user.id if not current_user.is_admin else (
                        int(request.form.get("account_id")) if request.form.get("account_id") else current_user.id
                    ),
                    actor=current_user.username,
                )
                flash("Vehicle registered successfully.", "success")
            elif action == "update":
                vid = int(request.form.get("vehicle_id"))
                veh = Vehicle.query.get_or_404(vid)
                if not current_user.is_admin and veh.account_id != current_user.id:
                    flash("You can only edit your own registered vehicles.", "danger")
                    return redirect(url_for("vehicles.vehicles"))
                _vehicle_manager.update_vehicle(
                    vehicle_id=vid,
                    owner_name=request.form.get("owner_name"),
                    owner_contact=request.form.get("owner_contact"),
                    vehicle_type=request.form.get("vehicle_type"),
                    vehicle_model=request.form.get("vehicle_model"),
                    vehicle_color=request.form.get("vehicle_color"),
                    actor=current_user.username,
                )
                flash("Vehicle details updated.", "success")
            elif action == "delete":
                vid = int(request.form.get("vehicle_id"))
                veh = Vehicle.query.get_or_404(vid)
                if not current_user.is_admin and veh.account_id != current_user.id:
                    flash("You can only delete your own vehicles.", "danger")
                    return redirect(url_for("vehicles.vehicles"))
                _vehicle_manager.delete_vehicle(vid, actor=current_user.username)
                flash("Vehicle deleted.", "success")
        except (ValidationError, DomainRuleError, ValueError) as exc:
            flash(str(exc), "danger")
        return redirect(url_for("vehicles.vehicles"))

    search = request.args.get("search", "")
    category = request.args.get("category", "")
    status = request.args.get("status", "")
    sort_by = request.args.get("sort_by", "newest")

    account_filter = None if current_user.is_admin else current_user.id
    vehicle_list = _vehicle_manager.list_vehicles(
        search=search,
        category=category,
        status=status,
        sort_by=sort_by,
        account_id=account_filter,
    )
    return render_template(
        "vehicles.html",
        vehicles=vehicle_list,
        categories=Config.VEHICLE_CATEGORIES,
        filters={
            "search": search,
            "category": category,
            "status": status,
            "sort_by": sort_by,
        },
    )


@vehicle_bp.route("/vehicles/import-csv", methods=["POST"])
@login_required
def import_vehicles_csv():
    """Validate and process an uploaded CSV file to bulk-import vehicles via Pandas."""
    uploaded = request.files.get("csv_file")
    if not uploaded or not uploaded.filename:
        flash("Please choose a CSV file to upload.", "danger")
        return redirect(url_for("vehicles.vehicles"))

    filename = uploaded.filename.lower()
    if not filename.endswith(".csv"):
        flash("Invalid file type. Only .csv files are permitted.", "danger")
        return redirect(url_for("vehicles.vehicles"))

    raw_bytes = uploaded.read()
    max_bytes = current_app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)
    if len(raw_bytes) == 0:
        flash("Uploaded CSV file is empty.", "danger")
        return redirect(url_for("vehicles.vehicles"))
    if len(raw_bytes) > max_bytes:
        flash("Uploaded CSV exceeds the 5 MB size limit.", "danger")
        return redirect(url_for("vehicles.vehicles"))

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        flash(f"Unable to parse CSV file: {exc}", "danger")
        return redirect(url_for("vehicles.vehicles"))

    required_cols = {"registration_number", "owner_name", "owner_contact", "vehicle_type"}
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing_cols = required_cols - set(df.columns)
    if missing_cols:
        flash(
            f"CSV missing required columns: {', '.join(sorted(missing_cols))}.",
            "danger",
        )
        return redirect(url_for("vehicles.vehicles"))

    imported = 0
    skipped = 0
    for _, row in df.head(500).iterrows():
        try:
            _vehicle_manager.add_vehicle(
                registration_number=str(row.get("registration_number", "")),
                owner_name=str(row.get("owner_name", "")),
                owner_contact=str(row.get("owner_contact", "")),
                vehicle_type=str(row.get("vehicle_type", "FOUR_WHEELER")),
                vehicle_model=str(row.get("vehicle_model", "Standard") or "Standard"),
                vehicle_color=str(row.get("vehicle_color", "Silver") or "Silver"),
                account_id=None if current_user.is_admin else current_user.id,
                actor=current_user.username,
            )
            imported += 1
        except (ValidationError, DomainRuleError, ValueError):
            skipped += 1

    flash(
        f"CSV import complete: {imported} vehicle(s) added, {skipped} skipped (duplicates or invalid rows).",
        "success" if imported > 0 else "warning",
    )
    return redirect(url_for("vehicles.vehicles"))


@vehicle_bp.route("/vehicles/<int:vehicle_id>")
@login_required
def vehicle_detail(vehicle_id: int):
    """Display full details and complete parking history for a single vehicle."""
    veh = Vehicle.query.get_or_404(vehicle_id)
    if not current_user.is_admin and veh.account_id != current_user.id:
        flash("Access denied.", "danger")
        return redirect(url_for("vehicles.vehicles"))
    history = _vehicle_manager.get_vehicle_history(vehicle_id)
    return render_template("vehicle_detail.html", history=history, vehicle=veh)
