"""Custom decorators for RBAC, exception handling, and audit logging."""

from functools import wraps
from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user


def admin_required(func):
    """Restrict route access exclusively to authenticated administrators."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_admin:
            if request.path.startswith("/api/") or request.is_json:
                return jsonify({"success": False, "error": "Administrator access required."}), 403
            flash("Administrator privileges are required to access this page.", "danger")
            return abort(403)
        return func(*args, **kwargs)

    return wrapper


def api_exception_handler(func):
    """Uniformly convert domain exceptions into JSON responses for API endpoints."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ValueError as exc:
            return jsonify({"success": False, "error": str(exc)}), 400
        except RuntimeError as exc:
            return jsonify({"success": False, "error": str(exc)}), 409
        except Exception as exc:  # pragma: no cover - defensive fallback
            return jsonify({"success": False, "error": f"Server error: {exc}"}), 500

    return wrapper
