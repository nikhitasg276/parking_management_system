"""VehicleManager: Registration, search, filtering, history, and duplicate prevention."""

from datetime import datetime
from typing import List, Optional
from config import Config
from models.parking_record import ParkingRecord
from models.vehicle import Vehicle
from services.base_service import BaseService
from utils.database import db
from utils.validators import (
    DomainRuleError,
    ValidationError,
    normalize_registration_number,
    validate_phone,
)


class VehicleManager(BaseService):
    """Manages registered vehicles and their parking histories."""

    def add_vehicle(
        self,
        registration_number: str,
        owner_name: str,
        owner_contact: str,
        vehicle_type: str,
        vehicle_model: str = "Standard",
        vehicle_color: str = "Silver",
        account_id: Optional[int] = None,
        actor: str = "SYSTEM",
    ) -> Vehicle:
        """Register a new vehicle while preventing duplicate registration numbers."""
        reg = normalize_registration_number(registration_number)
        if Vehicle.query.filter_by(registration_number=reg).first():
            raise ValidationError(f"Vehicle with registration '{reg}' already exists.")

        owner = (owner_name or "").strip()
        if not owner:
            raise ValidationError("Owner name is required.")
        contact = validate_phone(owner_contact)

        v_type = (vehicle_type or "").strip().upper()
        if v_type not in Config.VEHICLE_CATEGORIES:
            raise ValidationError(f"Invalid vehicle category: {v_type}")

        vehicle = Vehicle(
            registration_number=reg,
            owner_name=owner,
            owner_contact=contact,
            vehicle_type=v_type,
            vehicle_model=(vehicle_model or "Standard").strip(),
            vehicle_color=(vehicle_color or "Silver").strip(),
            registration_date=datetime.now(),
            account_id=account_id,
            vehicle_status="ACTIVE",
        )
        db.session.add(vehicle)
        self.log_audit(
            action="REGISTER_VEHICLE",
            entity_type="Vehicle",
            entity_id=reg,
            details=f"Registered {v_type} ({vehicle.vehicle_model}) for {owner}",
            user_id=account_id,
            username=actor,
        )
        db.session.commit()
        return vehicle

    def update_vehicle(
        self,
        vehicle_id: int,
        owner_name: Optional[str] = None,
        owner_contact: Optional[str] = None,
        vehicle_type: Optional[str] = None,
        vehicle_model: Optional[str] = None,
        vehicle_color: Optional[str] = None,
        vehicle_status: Optional[str] = None,
        actor: str = "SYSTEM",
    ) -> Vehicle:
        """Update existing vehicle details."""
        vehicle = db.session.get(Vehicle, vehicle_id)
        if not vehicle:
            raise ValidationError("Vehicle not found.")

        if owner_name:
            vehicle.owner_name = owner_name.strip()
        if owner_contact:
            vehicle.owner_contact = validate_phone(owner_contact)
        if vehicle_type:
            v_type = vehicle_type.strip().upper()
            if v_type not in Config.VEHICLE_CATEGORIES:
                raise ValidationError(f"Invalid vehicle category: {v_type}")
            vehicle.vehicle_type = v_type
        if vehicle_model is not None:
            vehicle.vehicle_model = vehicle_model.strip() or "Standard"
        if vehicle_color is not None:
            vehicle.vehicle_color = vehicle_color.strip() or "Silver"
        if vehicle_status:
            vehicle.vehicle_status = vehicle_status.strip().upper()

        self.log_audit(
            action="UPDATE_VEHICLE",
            entity_type="Vehicle",
            entity_id=vehicle.registration_number,
            details=f"Updated vehicle details ({vehicle.vehicle_type})",
            username=actor,
        )
        db.session.commit()
        return vehicle

    def delete_vehicle(self, vehicle_id: int, actor: str = "ADMIN") -> None:
        """Delete a vehicle if it is not currently parked."""
        vehicle = db.session.get(Vehicle, vehicle_id)
        if not vehicle:
            raise ValidationError("Vehicle not found.")
        active_record = ParkingRecord.query.filter_by(
            vehicle_id=vehicle.id, record_status="ACTIVE"
        ).first()
        if active_record or vehicle.vehicle_status == "PARKED":
            raise DomainRuleError(
                f"Vehicle {vehicle.registration_number} is currently parked and cannot be deleted."
            )
        reg = vehicle.registration_number
        db.session.delete(vehicle)
        self.log_audit(
            action="DELETE_VEHICLE",
            entity_type="Vehicle",
            entity_id=reg,
            details=f"Deleted vehicle record {reg}",
            username=actor,
        )
        db.session.commit()

    def list_vehicles(
        self,
        search: str = "",
        category: str = "",
        status: str = "",
        sort_by: str = "newest",
        account_id: Optional[int] = None,
    ) -> List[Vehicle]:
        """Search, filter, and sort vehicle records."""
        query = Vehicle.query
        if account_id is not None:
            query = query.filter(Vehicle.account_id == account_id)
        if category:
            query = query.filter(Vehicle.vehicle_type == category.strip().upper())
        if status:
            query = query.filter(Vehicle.vehicle_status == status.strip().upper())
        if search:
            term = f"%{search.strip()}%"
            query = query.filter(
                db.or_(
                    Vehicle.registration_number.ilike(term),
                    Vehicle.owner_name.ilike(term),
                    Vehicle.owner_contact.ilike(term),
                    Vehicle.vehicle_model.ilike(term),
                )
            )

        sort_map = {
            "newest": Vehicle.registration_date.desc(),
            "oldest": Vehicle.registration_date.asc(),
            "reg_asc": Vehicle.registration_number.asc(),
            "owner_asc": Vehicle.owner_name.asc(),
        }
        return query.order_by(sort_map.get(sort_by, Vehicle.registration_date.desc())).all()

    def get_vehicle_history(self, vehicle_id: int) -> dict:
        """Return vehicle details and complete parking + reservation history."""
        vehicle = db.session.get(Vehicle, vehicle_id)
        if not vehicle:
            raise ValidationError("Vehicle not found.")
        records = (
            vehicle.parking_records.order_by(ParkingRecord.entry_time.desc()).all()
        )
        return {
            "vehicle": vehicle.to_dict(),
            "records": [r.to_dict() for r in records],
            "total_visits": len(records),
            "currently_parked": vehicle.vehicle_status == "PARKED",
        }
