"""Payment database model."""

from datetime import datetime
from utils.database import db


class Payment(db.Model):
    """Represents a simulated billing and payment transaction."""

    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    payment_reference = db.Column(db.String(36), unique=True, nullable=False, index=True)
    parking_record_id = db.Column(
        db.Integer, db.ForeignKey("parking_records.id"), nullable=True, index=True
    )
    reservation_id = db.Column(
        db.Integer, db.ForeignKey("reservations.id"), nullable=True, index=True
    )
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    vehicle_registration = db.Column(db.String(24), nullable=False, index=True)
    ticket_id = db.Column(db.String(36), nullable=True, index=True)
    slot_number = db.Column(db.String(20), nullable=True)
    duration_display = db.Column(db.String(60), nullable=True, default="N/A")
    base_amount = db.Column(db.Float, nullable=False, default=0.0)
    additional_charges = db.Column(db.Float, nullable=False, default=0.0)
    discount_amount = db.Column(db.Float, nullable=False, default=0.0)
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    payment_date = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)
    payment_method = db.Column(db.String(20), nullable=False, default="UPI")
    payment_status = db.Column(db.String(20), nullable=False, default="PENDING", index=True)
    receipt_number = db.Column(db.String(36), unique=True, nullable=True)

    parking_record = db.relationship("ParkingRecord", back_populates="payment")
    reservation = db.relationship("Reservation", back_populates="payment")
    user = db.relationship("User", back_populates="payments")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "payment_reference": self.payment_reference,
            "parking_record_id": self.parking_record_id,
            "reservation_id": self.reservation_id,
            "vehicle_registration": self.vehicle_registration,
            "ticket_id": self.ticket_id or "RESERVATION",
            "slot_number": self.slot_number or "-",
            "duration_display": self.duration_display,
            "base_amount": self.base_amount,
            "additional_charges": self.additional_charges,
            "discount_amount": self.discount_amount,
            "total_amount": self.total_amount,
            "payment_date": self.payment_date.strftime("%Y-%m-%d %H:%M"),
            "payment_method": self.payment_method,
            "payment_status": self.payment_status,
            "receipt_number": self.receipt_number,
        }
