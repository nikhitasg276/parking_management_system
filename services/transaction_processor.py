"""TransactionProcessor: Coordinates end-to-end Vehicle Entry and Exit workflows."""

import uuid
from datetime import datetime
from typing import Dict, Optional
from config import Config
from models.parking_record import ParkingRecord
from models.reservation import Reservation
from models.vehicle import Vehicle
from services.alert_manager import AlertManager
from services.base_service import BaseService
from services.parking_fee_calculator import FeeBreakdown, ParkingFeeCalculator
from services.parking_slot_manager import ParkingSlotManager
from services.payment_manager import PaymentManager
from services.vehicle_manager import VehicleManager
from utils.database import db
from utils.validators import (
    DomainRuleError,
    ValidationError,
    normalize_registration_number,
    validate_phone,
)


class TransactionProcessor(BaseService):
    """Coordinates atomic Vehicle Entry, Exit, Slot Allocation, Billing, and Payments."""

    def __init__(
        self,
        slot_manager: Optional[ParkingSlotManager] = None,
        fee_calculator: Optional[ParkingFeeCalculator] = None,
        vehicle_manager: Optional[VehicleManager] = None,
        payment_manager: Optional[PaymentManager] = None,
        alert_manager: Optional[AlertManager] = None,
    ):
        super().__init__()
        self._alert_manager = alert_manager or AlertManager()
        self._slot_manager = slot_manager or ParkingSlotManager(self._alert_manager)
        self._fee_calculator = fee_calculator or ParkingFeeCalculator()
        self._vehicle_manager = vehicle_manager or VehicleManager()
        self._payment_manager = payment_manager or PaymentManager(self._alert_manager)

    def process_vehicle_entry(
        self,
        registration_number: str,
        owner_name: str,
        owner_contact: str,
        vehicle_category: str,
        preferred_zone: str = "",
        entry_time: Optional[datetime] = None,
        account_id: Optional[int] = None,
        actor: str = "ADMIN",
    ) -> ParkingRecord:
        """
        Execute deterministic vehicle entry workflow:
        1. Normalize & validate vehicle details.
        2. Prevent duplicate entry if vehicle is already parked.
        3. Register vehicle if new, or reuse existing record.
        4. Allocate compatible slot via ParkingSlotManager.
        5. Generate unique ticket ID and persist active ParkingRecord.
        """
        reg = normalize_registration_number(registration_number)
        category = (vehicle_category or "").strip().upper()
        if category not in Config.VEHICLE_CATEGORIES:
            raise ValidationError(f"Unsupported vehicle category: {category}")

        owner = (owner_name or "").strip()
        contact = validate_phone(owner_contact) if owner_contact else ""

        vehicle = Vehicle.query.filter_by(registration_number=reg).first()
        if vehicle:
            # Check for duplicate active entry
            active_rec = ParkingRecord.query.filter_by(
                vehicle_id=vehicle.id, record_status="ACTIVE"
            ).first()
            if active_rec or vehicle.vehicle_status == "PARKED":
                self._alert_manager.create_alert(
                    alert_type="DUPLICATE_ENTRY",
                    severity="WARNING",
                    related_vehicle=reg,
                    slot_id=active_rec.slot_id if active_rec else None,
                    parking_record_id=active_rec.id if active_rec else None,
                    description=f"Duplicate entry attempted for already parked vehicle {reg}.",
                    commit=True,
                )
                raise DomainRuleError(
                    f"Vehicle {reg} is already parked (Ticket: {active_rec.ticket_id if active_rec else 'ACTIVE'})."
                )
            if owner:
                vehicle.owner_name = owner
            if contact:
                vehicle.owner_contact = contact
            category = vehicle.vehicle_type
        else:
            if not owner:
                raise ValidationError("Owner name is required for new vehicles.")
            if not contact:
                raise ValidationError("Contact number is required for new vehicles.")
            vehicle = Vehicle(
                registration_number=reg,
                owner_name=owner,
                owner_contact=contact,
                vehicle_type=category,
                registration_date=datetime.now(),
                account_id=account_id,
                vehicle_status="ACTIVE",
            )
            db.session.add(vehicle)
            db.session.flush()

        slot = self._slot_manager.allocate_slot(
            vehicle_id=vehicle.id,
            vehicle_category=category,
            preferred_zone=preferred_zone,
            vehicle_reg=reg,
            commit=False,
        )

        entry_dt = entry_time or datetime.now()
        ticket_id = f"PKT-{uuid.uuid4().hex[:8].upper()}"
        record = ParkingRecord(
            ticket_id=ticket_id,
            vehicle_id=vehicle.id,
            slot_id=slot.id,
            user_id=vehicle.account_id or account_id,
            entry_time=entry_dt,
            record_status="ACTIVE",
        )
        vehicle.vehicle_status = "PARKED"
        db.session.add(record)

        self.log_audit(
            action="VEHICLE_ENTRY",
            entity_type="ParkingRecord",
            entity_id=ticket_id,
            details=f"{reg} ({category}) assigned to slot {slot.slot_number}",
            user_id=account_id,
            username=actor,
        )
        db.session.commit()
        return record

    def preview_exit_billing(
        self,
        identifier: str,
        exit_time: Optional[datetime] = None,
        discount_code: str = "NONE",
    ) -> Dict[str, object]:
        """Compute fee preview for an active parking ticket or registration number."""
        record = self._find_active_record(identifier)
        breakdown = self._fee_calculator.calculate_fee(
            vehicle_category=record.vehicle.vehicle_type,
            entry_time=record.entry_time,
            exit_time=exit_time or datetime.now(),
            discount_code=discount_code,
            slot_hourly_override=record.slot.hourly_rate if record.slot else None,
        )
        return {
            "record": record.to_dict(),
            "breakdown": breakdown.to_dict(),
        }

    def process_vehicle_exit(
        self,
        identifier: str,
        exit_time: Optional[datetime] = None,
        discount_code: str = "NONE",
        payment_method: str = "UPI",
        pay_now: bool = True,
        actor: str = "ADMIN",
    ) -> Dict[str, object]:
        """
        Execute vehicle exit workflow:
        1. Retrieve active record by ticket ID or vehicle registration.
        2. Compute duration & fee using ParkingFeeCalculator.
        3. Mark ParkingRecord COMPLETED and release ParkingSlot to AVAILABLE.
        4. Generate Payment record (PAID or PENDING).
        """
        record = self._find_active_record(identifier)
        exit_dt = exit_time or datetime.now()

        breakdown: FeeBreakdown = self._fee_calculator.calculate_fee(
            vehicle_category=record.vehicle.vehicle_type,
            entry_time=record.entry_time,
            exit_time=exit_dt,
            discount_code=discount_code,
            slot_hourly_override=record.slot.hourly_rate if record.slot else None,
        )

        record.exit_time = exit_dt
        record.duration_minutes = breakdown.duration_minutes
        record.calculated_fee = breakdown.subtotal
        record.discount_amount = breakdown.discount_amount
        record.final_fee = breakdown.final_amount
        record.record_status = "COMPLETED"

        if record.vehicle:
            record.vehicle.vehicle_status = "ACTIVE"

        # Complete any linked in-use reservation for this vehicle & slot
        in_use_res = Reservation.query.filter(
            Reservation.vehicle_id == record.vehicle_id,
            Reservation.slot_id == record.slot_id,
            Reservation.reservation_status == "CONFIRMED",
            Reservation.start_time <= exit_dt,
        ).first()
        if in_use_res:
            in_use_res.reservation_status = "COMPLETED"

        self._slot_manager.release_slot(record.slot_id, commit=False)

        payment_status = "PAID" if pay_now else "PENDING"
        payment = self._payment_manager.create_payment(
            vehicle_registration=record.vehicle.registration_number,
            total_amount=breakdown.final_amount,
            parking_record_id=record.id,
            user_id=record.user_id,
            ticket_id=record.ticket_id,
            slot_number=record.slot.slot_number if record.slot else "-",
            duration_display=breakdown.duration_display,
            base_amount=breakdown.initial_charge,
            additional_charges=round(
                breakdown.additional_hours_charge + breakdown.late_night_charge, 2
            ),
            discount_amount=breakdown.discount_amount,
            payment_method=payment_method,
            payment_status=payment_status,
            commit=False,
        )

        if not pay_now:
            self._alert_manager.create_alert(
                alert_type="PENDING_PAYMENT",
                severity="WARNING",
                related_vehicle=record.vehicle.registration_number,
                slot_id=record.slot_id,
                parking_record_id=record.id,
                description=(
                    f"Vehicle {record.vehicle.registration_number} exited with PENDING payment "
                    f"of ₹{breakdown.final_amount:.2f} (Ticket {record.ticket_id})."
                ),
                commit=False,
            )

        self.log_audit(
            action="VEHICLE_EXIT",
            entity_type="ParkingRecord",
            entity_id=record.ticket_id,
            details=(
                f"{record.vehicle.registration_number} exited slot "
                f"{record.slot.slot_number if record.slot else '-'}; fee=₹{breakdown.final_amount:.2f} ({payment_status})"
            ),
            user_id=record.user_id,
            username=actor,
        )
        db.session.commit()
        return {
            "record": record.to_dict(),
            "breakdown": breakdown.to_dict(),
            "payment": payment.to_dict(),
        }

    def _find_active_record(self, identifier: str) -> ParkingRecord:
        """Look up an active parking session by ticket ID or vehicle registration."""
        key = (identifier or "").strip().upper()
        if not key:
            raise ValidationError("Ticket ID or vehicle registration number is required.")

        record = ParkingRecord.query.filter_by(ticket_id=key, record_status="ACTIVE").first()
        if not record:
            cleaned_reg = key.replace(" ", "")
            vehicle = Vehicle.query.filter_by(registration_number=cleaned_reg).first()
            if vehicle:
                record = ParkingRecord.query.filter_by(
                    vehicle_id=vehicle.id, record_status="ACTIVE"
                ).first()

        if not record:
            self._alert_manager.create_alert(
                alert_type="INVALID_EXIT",
                severity="WARNING",
                related_vehicle=key,
                description=f"Invalid exit lookup for identifier '{key}' (no active parking session).",
                commit=True,
            )
            raise DomainRuleError(
                f"No active parking session found for Ticket ID or Registration '{key}'."
            )
        return record
