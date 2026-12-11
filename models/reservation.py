"""Reservation database model."""

from datetime import datetime
from utils.database import db


class Reservation(db.Model):
    """Represents a time-windowed advance parking slot reservation."""

    __tablename__ = "reservations"

    id = db.Column(db.Integer, primary_key=True)
    reservation_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False, index=True)
    slot_id = db.Column(db.Integer, db.ForeignKey("parking_slots.id"), nullable=False, index=True)
    reservation_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.DateTime, nullable=False, index=True)
    expected_end_time = db.Column(db.DateTime, nullable=False, index=True)
    reservation_status = db.Column(db.String(20), nullable=False, default="CONFIRMED", index=True)
    booking_amount = db.Column(db.Float, nullable=False, default=25.0)
    payment_status = db.Column(db.String(20), nullable=False, default="PAID")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    user = db.relationship("User", back_populates="reservations")
    vehicle = db.relationship("Vehicle", back_populates="reservations")
    slot = db.relationship("ParkingSlot", back_populates="reservations")
    payment = db.relationship(
        "Payment", back_populates="reservation", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        db.Index("idx_reservation_window", "slot_id", "start_time", "expected_end_time"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "reservation_code": self.reservation_code,
            "user_id": self.user_id,
            "username": self.user.username if self.user else None,
            "vehicle_id": self.vehicle_id,
            "registration_number": self.vehicle.registration_number if self.vehicle else None,
            "vehicle_type": self.vehicle.vehicle_type if self.vehicle else None,
            "slot_id": self.slot_id,
            "slot_number": self.slot.slot_number if self.slot else None,
            "parking_zone": self.slot.parking_zone if self.slot else None,
            "reservation_date": self.reservation_date.strftime("%Y-%m-%d"),
            "start_time": self.start_time.strftime("%Y-%m-%d %H:%M"),
            "expected_end_time": self.expected_end_time.strftime("%Y-%m-%d %H:%M"),
            "reservation_status": self.reservation_status,
            "booking_amount": self.booking_amount,
            "payment_status": self.payment_status,
        }
