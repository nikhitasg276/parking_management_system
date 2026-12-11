"""Authentication, registration, account profile, and system settings routes."""

import json
from urllib.parse import urlparse
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from config import Config
from models.system_setting import SystemSetting
from models.user import User
from services.base_service import BaseService
from utils.database import db
from utils.validators import ValidationError, validate_email, validate_phone

auth_bp = Blueprint("auth", __name__)
_audit = BaseService()


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate user with username/email and password."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.dashboard"))

    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip().lower()
        password = request.form.get("password") or ""
        user = (
            User.query.filter(
                db.or_(
                    db.func.lower(User.username) == identifier,
                    db.func.lower(User.email) == identifier,
                )
            ).first()
            if identifier
            else None
        )

        if not user or not user.check_password(password):
            flash("Invalid username/email or password.", "danger")
            return render_template("login.html"), 401
        if not user.is_active_account:
            flash("This account has been deactivated. Contact an administrator.", "warning")
            return render_template("login.html"), 403

        login_user(user, remember=bool(request.form.get("remember")))
        _audit.log_audit(
            action="USER_LOGIN",
            entity_type="User",
            entity_id=user.username,
            details=f"Logged in with role {user.role}",
            user_id=user.id,
            username=user.username,
            ip_address=request.remote_addr or "127.0.0.1",
        )
        db.session.commit()
        next_page = request.args.get("next")
        if next_page:
            parsed = urlparse(next_page)
            if parsed.netloc or parsed.scheme:
                next_page = None
        return redirect(next_page or url_for("dashboard.dashboard"))

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new standard driver account."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.dashboard"))

    if request.method == "POST":
        try:
            full_name = (request.form.get("full_name") or "").strip()
            username = (request.form.get("username") or "").strip().lower()
            email = validate_email(request.form.get("email") or "")
            phone = validate_phone(request.form.get("phone") or "")
            password = request.form.get("password") or ""
            confirm_pw = request.form.get("confirm_password") or ""

            if not full_name or len(full_name) < 2:
                raise ValidationError("Full name must be at least 2 characters.")
            if not username or len(username) < 3:
                raise ValidationError("Username must be at least 3 characters.")
            if password != confirm_pw:
                raise ValidationError("Passwords do not match.")
            if User.query.filter_by(username=username).first():
                raise ValidationError("Username is already taken.")
            if User.query.filter_by(email=email).first():
                raise ValidationError("Email address is already registered.")

            user = User(
                full_name=full_name,
                username=username,
                email=email,
                phone=phone,
                role="USER",
            )
            user.set_password(password)
            db.session.add(user)
            db.session.flush()
            _audit.log_audit(
                action="USER_REGISTER",
                entity_type="User",
                entity_id=username,
                details="Self-registered standard user account",
                user_id=user.id,
                username=username,
                ip_address=request.remote_addr or "127.0.0.1",
            )
            db.session.commit()
            flash("Registration successful! Please sign in.", "success")
            return redirect(url_for("auth.login"))
        except (ValidationError, ValueError) as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    return render_template("register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    """Sign out current user cleanly."""
    _audit.log_audit(
        action="USER_LOGOUT",
        entity_type="User",
        entity_id=current_user.username,
        details="Signed out",
        user_id=current_user.id,
        username=current_user.username,
    )
    db.session.commit()
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    """Manage user profile & password, plus rule-based pricing config for admins."""
    pricing_setting = SystemSetting.query.filter_by(setting_key="pricing_rules").first()
    pricing_rules = (
        json.loads(pricing_setting.setting_value)
        if pricing_setting
        else {k: dict(v) for k, v in Config.DEFAULT_PRICING_RULES.items()}
    )
    late_night_setting = SystemSetting.query.filter_by(setting_key="late_night_enabled").first()
    overstay_setting = SystemSetting.query.filter_by(setting_key="overstay_threshold_hours").first()

    if request.method == "POST":
        form_type = request.form.get("form_type", "profile")
        try:
            if form_type == "profile":
                current_user.full_name = (request.form.get("full_name") or current_user.full_name).strip()
                current_user.email = validate_email(request.form.get("email") or current_user.email)
                current_user.phone = validate_phone(request.form.get("phone") or current_user.phone)
                new_pw = request.form.get("new_password") or ""
                if new_pw:
                    current_user.set_password(new_pw)
                db.session.commit()
                flash("Account settings updated successfully.", "success")

            elif form_type == "pricing" and current_user.is_admin:
                updated_rules = {}
                for cat in Config.VEHICLE_CATEGORIES:
                    updated_rules[cat] = {
                        "first_hour": float(request.form.get(f"{cat}_first_hour", pricing_rules[cat]["first_hour"])),
                        "additional_hour": float(request.form.get(f"{cat}_additional_hour", pricing_rules[cat]["additional_hour"])),
                        "daily_max": float(request.form.get(f"{cat}_daily_max", pricing_rules[cat]["daily_max"])),
                        "late_night_surcharge": float(request.form.get(f"{cat}_late_night", pricing_rules[cat]["late_night_surcharge"])),
                    }
                if not pricing_setting:
                    pricing_setting = SystemSetting(setting_key="pricing_rules", setting_value=json.dumps(updated_rules))
                    db.session.add(pricing_setting)
                else:
                    pricing_setting.setting_value = json.dumps(updated_rules)

                ln_val = "true" if request.form.get("late_night_enabled") == "on" else "false"
                if not late_night_setting:
                    db.session.add(SystemSetting(setting_key="late_night_enabled", setting_value=ln_val))
                else:
                    late_night_setting.setting_value = ln_val

                os_hours = max(1, int(request.form.get("overstay_threshold_hours", 12)))
                if not overstay_setting:
                    db.session.add(SystemSetting(setting_key="overstay_threshold_hours", setting_value=str(os_hours)))
                else:
                    overstay_setting.setting_value = str(os_hours)

                _audit.log_audit(
                    action="UPDATE_SETTINGS",
                    entity_type="SystemSetting",
                    entity_id="pricing_rules",
                    details="Updated rule-based pricing and operational thresholds",
                    user_id=current_user.id,
                    username=current_user.username,
                )
                db.session.commit()
                pricing_rules = updated_rules
                flash("Rule-based pricing and alert thresholds saved.", "success")
        except Exception as exc:
            db.session.rollback()
            flash(str(exc), "danger")

        return redirect(url_for("auth.settings"))

    return render_template(
        "settings.html",
        pricing_rules=pricing_rules,
        late_night_enabled=(late_night_setting.setting_value == "true") if late_night_setting else True,
        overstay_threshold=int(overstay_setting.setting_value) if overstay_setting else Config.OVERSTAY_THRESHOLD_HOURS,
    )
