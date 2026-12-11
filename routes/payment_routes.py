"""Billing, simulated payment processing, refunds, and receipt routes."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from config import Config
from models.payment import Payment
from services.payment_manager import PaymentManager
from utils.validators import DomainRuleError, ValidationError

payment_bp = Blueprint("payments", __name__)
_payment_manager = PaymentManager()


@payment_bp.route("/payments")
@login_required
def payments():
    """Display billing and payment transactions with search and status filters."""
    search = request.args.get("search", "")
    status = request.args.get("status", "")
    user_filter = None if current_user.is_admin else current_user.id

    payment_list = _payment_manager.list_payments(
        search=search, status=status, user_id=user_filter
    )
    totals = _payment_manager.get_summary_totals()
    return render_template(
        "payments.html",
        payments=payment_list,
        totals=totals,
        payment_methods=Config.PAYMENT_METHODS,
        payment_statuses=Config.PAYMENT_STATUSES,
        filters={"search": search, "status": status},
    )


@payment_bp.route("/payments/<int:payment_id>/pay", methods=["POST"])
@login_required
def process_payment(payment_id: int):
    """Process a simulated payment for a pending/failed invoice."""
    pay = Payment.query.get_or_404(payment_id)
    if not current_user.is_admin and pay.user_id != current_user.id:
        flash("Access denied.", "danger")
        return redirect(url_for("payments.payments"))

    try:
        method = request.form.get("payment_method", "UPI")
        simulate_failure = request.form.get("simulate_failure") == "true"
        updated = _payment_manager.process_payment(
            payment_id=payment_id,
            payment_method=method,
            simulate_failure=simulate_failure,
            actor=current_user.username,
        )
        if updated.payment_status == "FAILED":
            flash(f"Simulated payment {updated.payment_reference} marked FAILED.", "warning")
        else:
            flash(
                f"Payment {updated.payment_reference} completed! Receipt: {updated.receipt_number}",
                "success",
            )
    except (ValidationError, DomainRuleError) as exc:
        flash(str(exc), "danger")
    return redirect(url_for("payments.payments"))


@payment_bp.route("/payments/<int:payment_id>/refund", methods=["POST"])
@login_required
def refund_payment(payment_id: int):
    """Refund an eligible paid transaction (admin only)."""
    if not current_user.is_admin:
        flash("Administrator privileges required to issue refunds.", "danger")
        return redirect(url_for("payments.payments"))
    try:
        reason = request.form.get("reason", "Administrative refund")
        updated = _payment_manager.refund_payment(
            payment_id=payment_id, reason=reason, actor=current_user.username
        )
        flash(f"Refund processed for {updated.payment_reference}.", "info")
    except (ValidationError, DomainRuleError) as exc:
        flash(str(exc), "danger")
    return redirect(url_for("payments.payments"))


@payment_bp.route("/payments/<int:payment_id>/receipt")
@login_required
def view_receipt(payment_id: int):
    """Render printable/downloadable payment receipt."""
    pay = Payment.query.get_or_404(payment_id)
    if not current_user.is_admin and pay.user_id != current_user.id:
        flash("Access denied.", "danger")
        return redirect(url_for("payments.payments"))
    return render_template("receipt.html", payment=pay)
