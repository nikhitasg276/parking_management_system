"""PaymentManager: Simulated billing, payment processing, receipts, and refunds."""

import uuid
from datetime import datetime
from typing import Dict, List, Optional
from config import Config
from models.payment import Payment
from services.alert_manager import AlertManager
from services.base_service import BaseService
from utils.database import db
from utils.validators import DomainRuleError, ValidationError


class PaymentManager(BaseService):
    """Handles simulated payments, receipt generation, refunds, and pending tracking."""

    def __init__(self, alert_manager: Optional[AlertManager] = None):
        super().__init__()
        self._alert_manager = alert_manager or AlertManager()

    def create_payment(
        self,
        vehicle_registration: str,
        total_amount: float,
        parking_record_id: Optional[int] = None,
        reservation_id: Optional[int] = None,
        user_id: Optional[int] = None,
        ticket_id: Optional[str] = None,
        slot_number: Optional[str] = None,
        duration_display: str = "N/A",
        base_amount: float = 0.0,
        additional_charges: float = 0.0,
        discount_amount: float = 0.0,
        payment_method: str = "UPI",
        payment_status: str = "PENDING",
        commit: bool = False,
    ) -> Payment:
        """Create a payment record with optional immediate completion."""
        method = (payment_method or "UPI").strip().upper()
        if method not in Config.PAYMENT_METHODS:
            raise ValidationError(f"Unsupported payment method: {method}")

        status = (payment_status or "PENDING").strip().upper()
        if status not in Config.PAYMENT_STATUSES:
            raise ValidationError(f"Invalid payment status: {status}")

        receipt_no = (
            f"RCPT-{uuid.uuid4().hex[:8].upper()}" if status == "PAID" else None
        )
        payment = Payment(
            payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
            parking_record_id=parking_record_id,
            reservation_id=reservation_id,
            user_id=user_id,
            vehicle_registration=vehicle_registration.upper(),
            ticket_id=ticket_id,
            slot_number=slot_number,
            duration_display=duration_display,
            base_amount=round(base_amount, 2),
            additional_charges=round(additional_charges, 2),
            discount_amount=round(discount_amount, 2),
            total_amount=round(total_amount, 2),
            payment_date=datetime.now(),
            payment_method=method,
            payment_status=status,
            receipt_number=receipt_no,
        )
        db.session.add(payment)
        if commit:
            db.session.commit()
        return payment

    def process_payment(
        self,
        payment_id: int,
        payment_method: str = "UPI",
        simulate_failure: bool = False,
        actor: str = "SYSTEM",
    ) -> Payment:
        """Process a pending or failed simulated payment and issue a receipt."""
        payment = db.session.get(Payment, payment_id)
        if not payment:
            raise ValidationError("Payment record not found.")
        if payment.payment_status == "PAID":
            return payment
        if payment.payment_status == "REFUNDED":
            raise DomainRuleError("Refunded payments cannot be re-processed.")

        method = (payment_method or "UPI").strip().upper()
        if method not in Config.PAYMENT_METHODS:
            raise ValidationError(f"Invalid payment method: {method}")

        payment.payment_method = method
        payment.payment_date = datetime.now()

        if simulate_failure:
            payment.payment_status = "FAILED"
            self._alert_manager.create_alert(
                alert_type="FAILED_PAYMENT",
                severity="WARNING",
                related_vehicle=payment.vehicle_registration,
                parking_record_id=payment.parking_record_id,
                description=f"Simulated payment {payment.payment_reference} failed via {method}.",
                commit=False,
            )
            self.log_audit(
                action="PAYMENT_FAILED",
                entity_type="Payment",
                entity_id=payment.payment_reference,
                details=f"Simulated payment failure via {method}",
                username=actor,
            )
            db.session.commit()
            return payment

        payment.payment_status = "PAID"
        if not payment.receipt_number:
            payment.receipt_number = f"RCPT-{uuid.uuid4().hex[:8].upper()}"

        self.log_audit(
            action="PROCESS_PAYMENT",
            entity_type="Payment",
            entity_id=payment.payment_reference,
            details=f"Paid ₹{payment.total_amount:.2f} via {method} ({payment.receipt_number})",
            username=actor,
        )
        db.session.commit()
        return payment

    def refund_payment(self, payment_id: int, reason: str = "Reservation cancelled", actor: str = "SYSTEM") -> Payment:
        """Refund an eligible paid transaction (e.g., cancelled advance reservation)."""
        payment = db.session.get(Payment, payment_id)
        if not payment:
            raise ValidationError("Payment record not found.")
        if payment.payment_status != "PAID":
            raise DomainRuleError("Only PAID transactions are eligible for refund.")
        payment.payment_status = "REFUNDED"
        self.log_audit(
            action="REFUND_PAYMENT",
            entity_type="Payment",
            entity_id=payment.payment_reference,
            details=f"Refunded ₹{payment.total_amount:.2f}: {reason}",
            username=actor,
        )
        db.session.commit()
        return payment

    def list_payments(
        self,
        search: str = "",
        status: str = "",
        user_id: Optional[int] = None,
    ) -> List[Payment]:
        """Search and filter payment transactions."""
        query = Payment.query
        if user_id is not None:
            query = query.filter(Payment.user_id == user_id)
        if status:
            query = query.filter(Payment.payment_status == status.strip().upper())
        if search:
            term = f"%{search.strip()}%"
            query = query.filter(
                db.or_(
                    Payment.payment_reference.ilike(term),
                    Payment.vehicle_registration.ilike(term),
                    Payment.ticket_id.ilike(term),
                    Payment.receipt_number.ilike(term),
                )
            )
        return query.order_by(Payment.payment_date.desc()).all()

    def get_summary_totals(self) -> Dict[str, float]:
        """Compute revenue and pending payment aggregates from actual records."""
        payments = Payment.query.all()
        paid = [p.total_amount for p in payments if p.payment_status == "PAID"]
        pending = [p.total_amount for p in payments if p.payment_status == "PENDING"]
        refunded = [p.total_amount for p in payments if p.payment_status == "REFUNDED"]
        return {
            "total_paid": round(sum(paid), 2),
            "total_pending": round(sum(pending), 2),
            "pending_count": len(pending),
            "total_refunded": round(sum(refunded), 2),
            "transaction_count": len(payments),
        }
