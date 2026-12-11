"""ParkingRecord database model."""

from datetime import datetime
from utils.database import db


class ParkingRecord(db.Model):
    """Represents a single vehicle entry-to-exit parking session."""

    __tablename__ = "parking_records"

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.String(36), unique=True, nullable=False, index=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False, index=True)
    slot_id = db.Column(db.Integer, db.ForeignKey("parking_slots.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    entry_time = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)
    exit_time = db.Column(db.DateTime, nullable=True, index=True)
    duration_minutes = db.Column(db.Integer, nullable=True)
    calculated_fee = db.Column(db.Float, nullable=False, default=0.0)
    discount_amount = db.Column(db.Float, nullable=False, default=0.0)
    final_fee = db.Column(db.Float, nullable=False, default=0.0)
    record_status = db.Column(db.String(20), nullable=False, default="ACTIVE", index=True)
    notes = db.Column(db.String(255), nullable=True)

    vehicle = db.relationship("Vehicle", back_populates="parking_records")
    slot = db.relationship("ParkingSlot", back_populates="parking_records")
    user = db.relationship("User")
    payment = db.relationship(
        "Payment", back_populates="parking_record", uselist=False, cascade="all, delete-orphan"
    )
    alerts = db.relationship("ParkingAlert", back_populates="parking_record", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "ticket_id": self.ticket_id,
            "vehicle_id": self.vehicle_id,
            "registration_number": self.vehicle.registration_number if self.vehicle else None,
            "vehicle_type": self.vehicle.vehicle_type if self.vehicle else None,
            "owner_name": self.vehicle.owner_name if self.vehicle else None,
            "slot_id": self.slot_id,
            "slot_number": self.slot.slot_number if self.slot else None,
            "parking_floor": self.slot.parking_floor if self.slot else None,
            "parking_zone": self.slot.parking_zone if self.slot else None,
            "entry_time": self.entry_time.strftime("%Y-%m-%d %H:%M"),
            "exit_time": self.exit_time.strftime("%Y-%m-%d %H:%M") if self.exit_time else None,
            "duration_minutes": self.duration_minutes,
            "calculated_fee": self.calculated_fee,
            "discount_amount": self.discount_amount,
            "final_fee": self.final_fee,
            "record_status": self.record_status,
            "payment_status": self.payment.payment_status if self.payment else "N/A",
        }
