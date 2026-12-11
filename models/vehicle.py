"""Vehicle database model."""

from datetime import datetime
from utils.database import db


class Vehicle(db.Model):
    """Represents a registered vehicle tracked by the parking system."""

    __tablename__ = "vehicles"

    id = db.Column(db.Integer, primary_key=True)
    registration_number = db.Column(db.String(24), unique=True, nullable=False, index=True)
    owner_name = db.Column(db.String(120), nullable=False)
    owner_contact = db.Column(db.String(20), nullable=False)
    vehicle_type = db.Column(db.String(30), nullable=False, index=True)
    vehicle_model = db.Column(db.String(80), nullable=True, default="Standard")
    vehicle_color = db.Column(db.String(40), nullable=True, default="Silver")
    registration_date = db.Column(db.DateTime, nullable=False, default=datetime.now)
    account_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    vehicle_status = db.Column(db.String(20), nullable=False, default="ACTIVE", index=True)

    owner_account = db.relationship("User", back_populates="vehicles")
    parking_records = db.relationship(
        "ParkingRecord",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    reservations = db.relationship(
        "Reservation",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "registration_number": self.registration_number,
            "owner_name": self.owner_name,
            "owner_contact": self.owner_contact,
            "vehicle_type": self.vehicle_type,
            "vehicle_model": self.vehicle_model,
            "vehicle_color": self.vehicle_color,
            "registration_date": self.registration_date.strftime("%Y-%m-%d %H:%M"),
            "account_id": self.account_id,
            "vehicle_status": self.vehicle_status,
        }
