"""Administrator routes for Parking Alerts, User Accounts, and Audit Logs."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from models.audit_log import AuditLog
from models.user import User
from services.alert_manager import AlertManager
from services.base_service import BaseService
from utils.database import db
from utils.decorators import admin_required
from utils.validators import ValidationError, validate_email, validate_phone

admin_bp = Blueprint("admin", __name__)
_alert_manager = AlertManager()
_audit = BaseService()


@admin_bp.route("/alerts")
@login_required
@admin_required
def alerts():
    """View, search, and filter parking alerts."""
    search = request.args.get("search", "")
    alert_type = request.args.get("alert_type", "")
    status = request.args.get("status", "")
    alert_list = _alert_manager.list_alerts(
        search=search, alert_type=alert_type, status=status
    )
    return render_template(
        "alerts.html",
        alerts=alert_list,
        alert_types=AlertManager.ALERT_TYPES,
        filters={"search": search, "alert_type": alert_type, "status": status},
    )


@admin_bp.route("/alerts/scan", methods=["POST"])
@login_required
@admin_required
def scan_alerts():
    """Trigger rule-based scan for overstays, pending payments, and expired reservations."""
    counts = _alert_manager.scan_operational_rules()
    flash(
        f"Rule scan complete: {counts['overstay']} overstay, "
        f"{counts['pending_payment']} pending payment, "
        f"{counts['expired_reservation']} expired reservation alerts processed.",
        "info",
    )
    return redirect(url_for("admin.alerts"))


@admin_bp.route("/alerts/<int:alert_id>/resolve", methods=["POST"])
@login_required
@admin_required
def resolve_alert(alert_id: int):
    """Resolve an open alert."""
    try:
        alert = _alert_manager.resolve_alert(alert_id, resolved_by=current_user.username)
        flash(f"Alert {alert.alert_code} marked as RESOLVED.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("admin.alerts"))


@admin_bp.route("/users", methods=["GET", "POST"])
@login_required
@admin_required
def users():
    """Manage user accounts, roles, and view recent audit logs."""
    if request.method == "POST":
        action = request.form.get("action", "create")
        try:
            if action == "create":
                full_name = (request.form.get("full_name") or "").strip()
                username = (request.form.get("username") or "").strip().lower()
                email = validate_email(request.form.get("email") or "")
                phone = validate_phone(request.form.get("phone") or "")
                role = (request.form.get("role") or "USER").upper()
                password = request.form.get("password") or "pass1234"
                if User.query.filter(
                    db.or_(User.username == username, User.email == email)
                ).first():
                    raise ValidationError("Username or email already exists.")
                u = User(
                    full_name=full_name,
                    username=username,
                    email=email,
                    phone=phone,
                    role="ADMIN" if role == "ADMIN" else "USER",
                )
                u.set_password(password)
                db.session.add(u)
                _audit.log_audit(
                    action="ADMIN_CREATE_USER",
                    entity_type="User",
                    entity_id=username,
                    details=f"Created account with role {u.role}",
                    user_id=current_user.id,
                    username=current_user.username,
                )
                db.session.commit()
                flash(f"User '{username}' created.", "success")
            elif action == "toggle_active":
                uid = int(request.form.get("user_id"))
                target = User.query.get_or_404(uid)
                if target.id == current_user.id:
                    raise ValidationError("You cannot deactivate your own active session.")
                target.is_active_account = not target.is_active_account
                _audit.log_audit(
                    action="TOGGLE_USER_STATUS",
                    entity_type="User",
                    entity_id=target.username,
                    details=f"is_active={target.is_active_account}",
                    user_id=current_user.id,
                    username=current_user.username,
                )
                db.session.commit()
                flash(f"Updated status for '{target.username}'.", "info")
            elif action == "change_role":
                uid = int(request.form.get("user_id"))
                target = User.query.get_or_404(uid)
                if target.id == current_user.id:
                    raise ValidationError("You cannot change your own role while logged in.")
                new_role = "ADMIN" if request.form.get("role") == "ADMIN" else "USER"
                target.role = new_role
                _audit.log_audit(
                    action="CHANGE_USER_ROLE",
                    entity_type="User",
                    entity_id=target.username,
                    details=f"Role updated to {new_role}",
                    user_id=current_user.id,
                    username=current_user.username,
                )
                db.session.commit()
                flash(f"Role for '{target.username}' set to {new_role}.", "success")
        except (ValidationError, ValueError) as exc:
            db.session.rollback()
            flash(str(exc), "danger")
        return redirect(url_for("admin.users"))

    user_list = User.query.order_by(User.created_at.desc()).all()
    audit_logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(25).all()
    return render_template("users.html", users=user_list, audit_logs=audit_logs)
