"""ParkingSlotManager: Rule-based parking slot allocation, release, and lifecycle management."""

from datetime import datetime
from typing import Dict, List, Optional
from config import Config
from models.parking_slot import ParkingSlot
from models.reservation import Reservation
from services.alert_manager import AlertManager
from services.base_service import BaseService
from utils.database import db
from utils.validators import DomainRuleError, ValidationError, validate_positive_float


class ParkingSlotManager(BaseService):
    """Encapsulates all parking slot CRUD, availability tracking, and allocation rules."""

    SLOT_TYPE_MAP = {
        "TWO_WHEELER": "COMPACT",
        "FOUR_WHEELER": "STANDARD",
        "ELECTRIC_VEHICLE": "EV_CHARGING",
        "PREMIUM": "VIP_PREMIUM",
        "ACCESSIBLE": "ACCESSIBLE",
    }

    def __init__(self, alert_manager: Optional[AlertManager] = None):
        super().__init__()
        self._alert_manager = alert_manager or AlertManager()

    def create_slot(
        self,
        slot_number: str,
        parking_floor: str,
        parking_zone: str,
        vehicle_category: str,
        hourly_rate: Optional[float] = None,
        slot_type: Optional[str] = None,
        slot_status: str = "AVAILABLE",
        notes: str = "",
        actor: str = "ADMIN",
    ) -> ParkingSlot:
        """Create a new parking slot after validating uniqueness and domain rules."""
        cleaned_num = (slot_number or "").strip().upper()
        if not cleaned_num:
            raise ValidationError("Slot number is required.")
        if ParkingSlot.query.filter_by(slot_number=cleaned_num).first():
            raise ValidationError(f"Slot number '{cleaned_num}' already exists.")

        category = (vehicle_category or "").strip().upper()
        if category not in Config.VEHICLE_CATEGORIES:
            raise ValidationError(f"Unsupported vehicle category: {category}")

        status = (slot_status or "AVAILABLE").strip().upper()
        if status not in Config.SLOT_STATUSES:
            raise ValidationError(f"Invalid slot status: {status}")

        default_rate = Config.DEFAULT_PRICING_RULES[category]["first_hour"]
        rate = (
            validate_positive_float(hourly_rate, "Hourly rate")
            if hourly_rate is not None and str(hourly_rate).strip() != ""
            else default_rate
        )

        slot = ParkingSlot(
            slot_number=cleaned_num,
            parking_floor=(parking_floor or "F1").strip().upper(),
            parking_zone=(parking_zone or "Zone A").strip(),
            slot_type=(slot_type or self.SLOT_TYPE_MAP.get(category, "STANDARD")).upper(),
            vehicle_category=category,
            slot_status=status,
            hourly_rate=rate,
            notes=notes.strip() if notes else "",
        )
        db.session.add(slot)
        self.log_audit(
            action="CREATE_SLOT",
            entity_type="ParkingSlot",
            entity_id=cleaned_num,
            details=f"Created {category} slot on {slot.parking_floor}/{slot.parking_zone}",
            username=actor,
        )
        db.session.commit()
        return slot

    def list_slots(
        self,
        floor: str = "",
        zone: str = "",
        category: str = "",
        status: str = "",
        search: str = "",
    ) -> List[ParkingSlot]:
        """View and filter parking slots."""
        query = ParkingSlot.query
        if floor:
            query = query.filter(ParkingSlot.parking_floor == floor.strip().upper())
        if zone:
            query = query.filter(ParkingSlot.parking_zone == zone.strip())
        if category:
            query = query.filter(ParkingSlot.vehicle_category == category.strip().upper())
        if status:
            query = query.filter(ParkingSlot.slot_status == status.strip().upper())
        if search:
            term = f"%{search.strip()}%"
            query = query.filter(
                db.or_(
                    ParkingSlot.slot_number.ilike(term),
                    ParkingSlot.parking_zone.ilike(term),
                    ParkingSlot.parking_floor.ilike(term),
                )
            )
        return query.order_by(ParkingSlot.parking_floor, ParkingSlot.slot_number).all()

    def get_slot(self, slot_id: int) -> ParkingSlot:
        """Retrieve a single slot or raise ValidationError."""
        slot = db.session.get(ParkingSlot, slot_id)
        if not slot:
            raise ValidationError("Parking slot not found.")
        return slot

    def update_slot(
        self,
        slot_id: int,
        parking_floor: Optional[str] = None,
        parking_zone: Optional[str] = None,
        vehicle_category: Optional[str] = None,
        hourly_rate: Optional[float] = None,
        slot_status: Optional[str] = None,
        notes: Optional[str] = None,
        actor: str = "ADMIN",
    ) -> ParkingSlot:
        """Update slot attributes while protecting active occupied slots."""
        slot = self.get_slot(slot_id)
        if slot.slot_status == "OCCUPIED" and slot_status and slot_status.upper() != "OCCUPIED":
            raise DomainRuleError(
                f"Slot {slot.slot_number} is currently OCCUPIED and cannot change status directly."
            )

        if parking_floor:
            slot.parking_floor = parking_floor.strip().upper()
        if parking_zone:
            slot.parking_zone = parking_zone.strip()
        if vehicle_category:
            cat = vehicle_category.strip().upper()
            if cat not in Config.VEHICLE_CATEGORIES:
                raise ValidationError(f"Unsupported vehicle category: {cat}")
            slot.vehicle_category = cat
            slot.slot_type = self.SLOT_TYPE_MAP.get(cat, "STANDARD")
        if hourly_rate is not None and str(hourly_rate).strip() != "":
            slot.hourly_rate = validate_positive_float(hourly_rate, "Hourly rate")
        if slot_status:
            new_status = slot_status.strip().upper()
            if new_status not in Config.SLOT_STATUSES:
                raise ValidationError(f"Invalid slot status: {new_status}")
            slot.slot_status = new_status
            if new_status == "MAINTENANCE":
                self._alert_manager.create_alert(
                    alert_type="SLOT_MAINTENANCE",
                    severity="INFO",
                    slot_id=slot.id,
                    description=f"Slot {slot.slot_number} placed under MAINTENANCE.",
                    commit=False,
                )
        if notes is not None:
            slot.notes = notes.strip()

        slot.updated_at = datetime.now()
        self.log_audit(
            action="UPDATE_SLOT",
            entity_type="ParkingSlot",
            entity_id=slot.slot_number,
            details=f"Updated slot status={slot.slot_status}, rate={slot.hourly_rate}",
            username=actor,
        )
        db.session.commit()
        return slot

    def set_maintenance(self, slot_id: int, enable: bool, notes: str = "", actor: str = "ADMIN") -> ParkingSlot:
        """Toggle maintenance mode on a slot."""
        slot = self.get_slot(slot_id)
        if slot.slot_status == "OCCUPIED":
            raise DomainRuleError(f"Cannot put occupied slot {slot.slot_number} under maintenance.")
        if enable:
            slot.slot_status = "MAINTENANCE"
            slot.notes = notes or "Scheduled maintenance"
            self._alert_manager.create_alert(
                alert_type="SLOT_MAINTENANCE",
                severity="INFO",
                slot_id=slot.id,
                description=f"Slot {slot.slot_number} marked as MAINTENANCE ({slot.notes}).",
                commit=False,
            )
        else:
            slot.slot_status = "AVAILABLE"
            slot.notes = notes or ""
        self.log_audit(
            action="MAINTENANCE_TOGGLE",
            entity_type="ParkingSlot",
            entity_id=slot.slot_number,
            details=f"Maintenance={'ON' if enable else 'OFF'}",
            username=actor,
        )
        db.session.commit()
        return slot

    def delete_slot(self, slot_id: int, actor: str = "ADMIN") -> None:
        """Delete a parking slot if it is not occupied or tied to active reservations."""
        slot = self.get_slot(slot_id)
        if slot.slot_status == "OCCUPIED":
            raise DomainRuleError(f"Cannot delete occupied slot {slot.slot_number}.")
        if slot.parking_records.count() > 0:
            raise DomainRuleError(
                f"Cannot delete slot {slot.slot_number} because it has historical parking records. Mark it MAINTENANCE instead."
            )
        num = slot.slot_number
        db.session.delete(slot)
        self.log_audit(
            action="DELETE_SLOT",
            entity_type="ParkingSlot",
            entity_id=num,
            details=f"Deleted parking slot {num}",
            username=actor,
        )
        db.session.commit()

    def allocate_slot(
        self,
        vehicle_id: int,
        vehicle_category: str,
        preferred_zone: str = "",
        vehicle_reg: str = "",
        commit: bool = False,
    ) -> ParkingSlot:
        """
        Rule-based deterministic slot allocation algorithm:
        1. Check if the vehicle already holds an active CONFIRMED reservation right now.
        2. Else search AVAILABLE slots matching exact vehicle_category in preferred_zone.
        3. Else search AVAILABLE slots matching exact vehicle_category across all zones/floors.
        4. Prevent double allocation by verifying slot_status == 'AVAILABLE' before locking.
        """
        category = (vehicle_category or "").strip().upper()
        if category not in Config.VEHICLE_CATEGORIES:
            raise ValidationError(f"Invalid vehicle category: {category}")

        # Rule 1: Honor active confirmed reservation for this vehicle
        now = datetime.now()
        active_res = (
            Reservation.query.filter(
                Reservation.vehicle_id == vehicle_id,
                Reservation.reservation_status == "CONFIRMED",
                Reservation.start_time <= now,
                Reservation.expected_end_time >= now,
            )
            .order_by(Reservation.start_time.asc())
            .first()
        )
        if active_res and active_res.slot and active_res.slot.slot_status in ("RESERVED", "AVAILABLE"):
            slot = active_res.slot
            slot.slot_status = "OCCUPIED"
            slot.current_vehicle_id = vehicle_id
            slot.reservation_status = "IN_USE"
            slot.updated_at = now
            if commit:
                db.session.commit()
            return slot

        # Rule 2: Preferred zone + exact category
        base_query = ParkingSlot.query.filter(
            ParkingSlot.slot_status == "AVAILABLE",
            ParkingSlot.vehicle_category == category,
        )
        slot = None
        if preferred_zone:
            slot = (
                base_query.filter(ParkingSlot.parking_zone == preferred_zone.strip())
                .order_by(ParkingSlot.parking_floor.asc(), ParkingSlot.slot_number.asc())
                .first()
            )

        # Rule 3: Any zone + exact category
        if not slot:
            slot = base_query.order_by(
                ParkingSlot.parking_floor.asc(), ParkingSlot.slot_number.asc()
            ).first()

        if not slot:
            self._alert_manager.create_alert(
                alert_type="NO_AVAILABLE_SLOTS",
                severity="CRITICAL",
                related_vehicle=vehicle_reg or None,
                description=f"No AVAILABLE slots for category {category} (preferred zone: {preferred_zone or 'Any'}).",
                commit=True,
            )
            raise DomainRuleError(
                f"No available parking slots for category {category.replace('_', ' ').title()}."
            )

        # Atomic guard against double allocation
        if slot.slot_status != "AVAILABLE" or slot.current_vehicle_id is not None:
            self._alert_manager.create_alert(
                alert_type="UNAUTHORIZED_ALLOCATION",
                severity="CRITICAL",
                related_vehicle=vehicle_reg or None,
                slot_id=slot.id,
                description=f"Prevented double allocation on slot {slot.slot_number}.",
                commit=True,
            )
            raise DomainRuleError(f"Slot {slot.slot_number} is no longer available.")

        slot.slot_status = "OCCUPIED"
        slot.current_vehicle_id = vehicle_id
        slot.reservation_status = "NONE"
        slot.updated_at = now
        if commit:
            db.session.commit()
        return slot

    def release_slot(self, slot_id: int, commit: bool = False) -> ParkingSlot:
        """Release an occupied parking slot back to AVAILABLE."""
        slot = self.get_slot(slot_id)
        slot.slot_status = "AVAILABLE"
        slot.current_vehicle_id = None
        slot.reservation_status = "NONE"
        slot.updated_at = datetime.now()
        if commit:
            db.session.commit()
        return slot

    def reserve_slot(self, slot_id: int, commit: bool = False) -> ParkingSlot:
        """Mark an available slot as RESERVED."""
        slot = self.get_slot(slot_id)
        if slot.slot_status == "MAINTENANCE":
            raise DomainRuleError(f"Slot {slot.slot_number} is under maintenance.")
        if slot.slot_status == "OCCUPIED":
            raise DomainRuleError(f"Slot {slot.slot_number} is currently occupied.")
        slot.slot_status = "RESERVED"
        slot.reservation_status = "RESERVED"
        slot.updated_at = datetime.now()
        if commit:
            db.session.commit()
        return slot

    def get_availability_summary(self) -> Dict[str, object]:
        """Compute live slot availability, unavailability, and occupancy metrics."""
        slots = ParkingSlot.query.all()
        total = len(slots)
        counts = {
            status: sum(1 for s in slots if s.slot_status == status)
            for status in Config.SLOT_STATUSES
        }
        unavailable = [s.to_dict() for s in slots if s.slot_status != "AVAILABLE"]
        occupancy_pct = round((counts["OCCUPIED"] / total) * 100.0, 1) if total else 0.0
        by_category = {
            cat: {
                "total": sum(1 for s in slots if s.vehicle_category == cat),
                "available": sum(
                    1 for s in slots if s.vehicle_category == cat and s.slot_status == "AVAILABLE"
                ),
                "occupied": sum(
                    1 for s in slots if s.vehicle_category == cat and s.slot_status == "OCCUPIED"
                ),
            }
            for cat in Config.VEHICLE_CATEGORIES
        }
        return {
            "total": total,
            "available": counts["AVAILABLE"],
            "occupied": counts["OCCUPIED"],
            "reserved": counts["RESERVED"],
            "maintenance": counts["MAINTENANCE"],
            "unavailable_count": len(unavailable),
            "unavailable_slots": unavailable,
            "occupancy_percentage": occupancy_pct,
            "by_category": by_category,
        }
