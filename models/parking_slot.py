"""ParkingSlot database model."""

from datetime import datetime
from utils.database import db


class ParkingSlot(db.Model):
    """Represents an individual physical parking bay in the facility."""

    __tablename__ = "parking_slots"

    id = db.Column(db.Integer, primary_key=True)
    slot_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    parking_floor = db.Column(db.String(20), nullable=False, index=True)
    parking_zone = db.Column(db.String(20), nullable=False, index=True)
    slot_type = db.Column(db.String(30), nullable=False, default="STANDARD")
    vehicle_category = db.Column(db.String(30), nullable=False, index=True)
    slot_status = db.Column(db.String(20), nullable=False, default="AVAILABLE", index=True)
    hourly_rate = db.Column(db.Float, nullable=False, default=40.0)
    current_vehicle_id = db.Column(
        db.Integer, db.ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reservation_status = db.Column(db.String(20), nullable=False, default="NONE")
    notes = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    current_vehicle = db.relationship("Vehicle", foreign_keys=[current_vehicle_id])
    parking_records = db.relationship("ParkingRecord", back_populates="slot", lazy="dynamic")
    reservations = db.relationship("Reservation", back_populates="slot", lazy="dynamic")
    alerts = db.relationship("ParkingAlert", back_populates="slot", lazy="dynamic")

    __table_args__ = (
        db.Index("idx_slot_lookup", "slot_status", "vehicle_category", "parking_zone"),
    )

    def to_dict(self) -> dict:
        active_record = None
        if self.slot_status == "OCCUPIED" and self.current_vehicle_id:
            active_record = self.parking_records.filter_by(record_status="ACTIVE").first()

        return {
            "id": self.id,
            "slot_number": self.slot_number,
            "parking_floor": self.parking_floor,
            "parking_zone": self.parking_zone,
            "slot_type": self.slot_type,
            "vehicle_category": self.vehicle_category,
            "slot_status": self.slot_status,
            "hourly_rate": self.hourly_rate,
            "current_vehicle_id": self.current_vehicle_id,
            "current_vehicle_reg": (
                self.current_vehicle.registration_number if self.current_vehicle else None
            ),
            "entry_time": (
                active_record.entry_time.strftime("%Y-%m-%d %H:%M")
                if active_record
                else None
            ),
            "ticket_id": active_record.ticket_id if active_record else None,
            "reservation_status": self.reservation_status,
            "notes": self.notes or "",
        }
